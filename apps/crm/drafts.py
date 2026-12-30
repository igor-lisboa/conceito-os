"""AI drafts of the first message to a lead (CRM-004, CRM-007, CRM-009, CRM-020; D-119, D-214).

The draft is written only from the rationale a person wrote, never from the lead's name or contact (SEC-013). A person
changes it and approves it, and that is recorded. The product sends nothing: the person copies the approved text.
Somebody who opted out gets no draft, no change and no approval.
"""

from django.db import transaction
from django.utils import timezone

from apps.accounts.permissions import Capability, require_capability
from apps.ai import services as ai
from apps.core.audit import record_event
from apps.core.exceptions import DomainError, NotFound

from .models import Lead, OutreachDraft

TASK = "crm.outreach"
MAX_LENGTH = 2000


def _lead(membership, pk):
    require_capability(membership, Capability.MANAGE_CRM)
    lead = Lead.objects.select_for_update().filter(organization=membership.organization, pk=pk).first()
    if lead is None:
        raise NotFound("Lead not found.")
    if lead.is_anonymized:
        raise DomainError("An anonymized lead cannot be changed.")
    if lead.opted_out:
        raise DomainError("This person asked for no new contact.")
    return lead


def _open_draft(lead):
    draft = lead.drafts.filter(approved_at__isnull=True).first()
    if draft is None:
        raise DomainError("There is no draft waiting for approval.")
    return draft


def _audit(membership, action, draft):
    record_event(organization=membership.organization, actor=membership.user, action=f"outreach_draft.{action}",
                 entity=draft, metadata={"lead_id": str(draft.lead_id), "provider": draft.provider})


def generate(membership, pk):
    """A new draft in place of the one not approved yet. If the AI fails, the draft that was there stays."""
    with transaction.atomic():
        lead = _lead(membership, pk)
    if not lead.rationale.strip() or lead.lookup_date is None:
        raise DomainError("Write the rationale and the lookup date of the lead first: the draft is made from them.")
    # Outside the transaction: a refused request must stay recorded, and a slow provider must hold no lock.
    text = ai.write(membership, TASK, {"agency": membership.organization.name, "evidence": lead.rationale.strip()})
    with transaction.atomic():
        lead = _lead(membership, pk)
        lead.drafts.filter(approved_at__isnull=True).delete()
        draft = OutreachDraft.objects.create(
            organization=membership.organization, lead=lead, text=text[:MAX_LENGTH], evidence=lead.rationale,
            evidence_date=lead.lookup_date, provider=ai.provider().name, created_by=membership.user)
        _audit(membership, "written", draft)
    return draft


def _changed(draft, text):
    text = (text or "").strip()
    if not text:
        raise DomainError("The message cannot be empty.")
    if len(text) > MAX_LENGTH:
        raise DomainError("The text is too long.")
    if text != draft.text.strip().replace("\r\n", "\n"):
        draft.text, draft.edited_at = text, timezone.now()


@transaction.atomic
def save(membership, pk, text):
    draft = _open_draft(_lead(membership, pk))
    _changed(draft, text.replace("\r\n", "\n"))
    draft.save()
    return draft


@transaction.atomic
def approve(membership, pk, text):
    """The recorded human approval (AI-001). The approved text never changes; another message is another draft."""
    draft = _open_draft(_lead(membership, pk))
    _changed(draft, text.replace("\r\n", "\n"))
    draft.approved_by, draft.approved_at = membership.user, timezone.now()
    draft.save()
    _audit(membership, "approved", draft)
    return draft


@transaction.atomic
def discard(membership, pk):
    draft = _open_draft(_lead(membership, pk))
    _audit(membership, "discarded", draft)
    draft.delete()
