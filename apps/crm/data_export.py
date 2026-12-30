"""A copy of one lead's data, for a prospect who asks for it (SEC-009, D-101)."""

from apps.accounts.permissions import Capability, require_capability
from apps.core.audit import record_event
from apps.core.exceptions import DomainError
from apps.tasks.models import Task

from .models import ProposalDocument

LEAD_DATA_EXPORTED = "lead.data_exported"


def export_lead_data(membership, lead):
    require_capability(membership, Capability.MANAGE_CRM)
    if lead.organization_id != membership.organization_id:
        raise DomainError("This lead belongs to another organization.")
    record_event(
        organization=membership.organization, actor=membership.user, action=LEAD_DATA_EXPORTED, entity=lead,
    )
    return {
        "company": membership.organization.name,
        "lead": {
            "name": lead.name, "contact": lead.contact, "source": lead.source, "stage": lead.stage,
            "notes": lead.notes, "rationale": lead.rationale, "decline_reason": lead.decline_reason,
            "fit": lead.fit, "lookup_date": lead.lookup_date,
            "next_action": lead.next_action, "next_action_date": lead.next_action_date,
            "opted_out": lead.opted_out_at, "created": lead.created_at, "updated": lead.updated_at,
        },
        "stage_moves": list(lead.moves.order_by("moved_at").values("from_stage", "to_stage", "moved_at")),
        "message_drafts": list(
            lead.drafts.order_by("created_at").values("text", "evidence", "evidence_date", "created_at", "approved_at")
        ),
        "tasks": list(
            Task.all_objects.filter(lead=lead).order_by("created_at").values("title", "notes", "due_date", "done_at")
        ),
        "proposals": list(
            lead.proposals.order_by("created_at").values("title", "amount", "currency", "status", "created_at")
        ),
        "documents": list(
            ProposalDocument.objects.filter(proposal__lead=lead).order_by("created_at").values(
                "kind", "number", "sections", "sent_on", "accepted", "answered_by", "answered_on", "signed_url")
        ),
    }
