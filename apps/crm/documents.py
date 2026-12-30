"""Proposal and contract texts: templates, versions, sent and answered (DLV-204; ONB-001 to ONB-004, ONB-021; D-201).

The PDF is the browser's "save as PDF" of the print page (D-109). Nothing here sends anything: a person sends the
document and records that it was sent, and later what the other side answered.
"""

import re

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import transaction
from django.db.models import Q
from django.utils.formats import date_format
from django.utils.translation import gettext_lazy as _

from apps.accounts.permissions import Capability, has_capability, require_capability
from apps.clients.queries import visible_clients
from apps.core.audit import record_event
from apps.core.exceptions import DomainError, NotFound
from apps.core.timezones import company_today

from .models import DocumentKind, DocumentTemplate, Proposal, ProposalDocument, ProposalStatus

PROPOSAL, CONTRACT = DocumentKind.PROPOSAL.value, DocumentKind.CONTRACT.value
SECTION_MAX_LENGTH = 60000

# ONB-001, in its order. A contract is one text.
SECTIONS = {
    PROPOSAL: (
        ("diagnosis", _("Short diagnosis")),
        ("goals", _("Goals")),
        ("deliverables", _("Deliverables")),
        ("limits", _("Limits")),
        ("pricing", _("Pricing")),
        ("terms", _("Terms")),
        ("next_steps", _("Next steps")),
    ),
    CONTRACT: (("text", _("Contract text")),),
}
# Prices are for the CRM people; contracts are for the owner (role matrix, D-38, CLI-017).
CAPABILITIES = {PROPOSAL: Capability.MANAGE_CRM, CONTRACT: Capability.EDIT_CLIENT_ADMIN}

PLACEHOLDERS = (
    ("client", _("Name of the client or lead")),
    ("legal_name", _("Legal name of the client")),
    ("cnpj", _("Company number of the client")),
    ("address", _("Address of the client")),
    ("contact", _("Contact person")),
    ("agency", _("Name of the agency")),
    ("title", _("Title of the proposal")),
    ("amount", _("Amount of the proposal")),
    ("date", _("Date the version was made")),
)
_PLACEHOLDER = re.compile(r"\{[a-z_]+\}")


def allowed_kinds(membership):
    return [kind for kind in (PROPOSAL, CONTRACT) if has_capability(membership, CAPABILITIES[kind])]


def _require_kind(membership, kind):
    if kind not in CAPABILITIES:
        raise DomainError("Unknown document type.")
    require_capability(membership, CAPABILITIES[kind])


def _clean_sections(kind, given):
    sections = {}
    for key, _label in SECTIONS[kind]:
        text = str(given.get(key) or "").strip()
        if len(text) > SECTION_MAX_LENGTH:
            raise DomainError("The text is too long.")
        if text:
            sections[key] = text
    return sections


def _audit(membership, action, entity, **metadata):
    record_event(organization=membership.organization, actor=membership.user, action=action, entity=entity,
                 metadata=metadata)


# --- templates -------------------------------------------------------------------------------------------------------


def templates(membership, kind=None):
    rows = DocumentTemplate.objects.filter(organization=membership.organization, kind__in=allowed_kinds(membership))
    return rows.filter(kind=kind) if kind else rows


def template_of(membership, pk):
    template = templates(membership).filter(pk=pk).first()
    if template is None:
        raise NotFound("Template not found.")
    return template


@transaction.atomic
def save_template(membership, kind, name, given, template=None):
    """Create or change a template. A contract whose text changed needs a new legal review."""
    _require_kind(membership, kind)
    name = (name or "").strip()
    if not name:
        raise DomainError("Enter a name for the template.")
    if len(name) > 120:
        raise DomainError("The name is too long.")
    sections = _clean_sections(kind, given)
    if not sections:
        raise DomainError("Write the text of the template.")
    is_new = template is None
    template = template or DocumentTemplate(organization=membership.organization, kind=kind)
    if template.sections != sections:
        template.reviewed_by, template.reviewed_on = "", None
    template.name, template.sections = name, sections
    template.save()
    _audit(membership, "document_template.created" if is_new else "document_template.changed", template, kind=kind)
    return template


@transaction.atomic
def record_review(membership, template, reviewer, on):
    """ONB-003: who the legal professional was and when. The platform records it; it does not judge the text."""
    _require_kind(membership, template.kind)
    reviewer = (reviewer or "").strip()
    if template.kind != CONTRACT:
        raise DomainError("Only contract templates need a legal review.")
    if not reviewer:
        raise DomainError("Enter who reviewed the text.")
    if on is None or on > company_today(membership.organization):
        raise DomainError("Enter the date of the review, up to today.")
    template.reviewed_by, template.reviewed_on = reviewer[:160], on
    template.save(update_fields=["reviewed_by", "reviewed_on", "updated_at"])
    _audit(membership, "document_template.reviewed", template, on=on.isoformat())
    return template


@transaction.atomic
def delete_template(membership, template):
    """Hidden, never erased. The documents made from it keep their own text."""
    _require_kind(membership, template.kind)
    template.delete()
    _audit(membership, "document_template.deleted", template, kind=template.kind)


# --- documents -------------------------------------------------------------------------------------------------------


def proposal_of(membership, pk):
    require_capability(membership, Capability.MANAGE_CRM)
    proposal = Proposal.objects.filter(organization=membership.organization, pk=pk).select_related(
        "client", "lead__client").first()
    if proposal is None:
        raise NotFound("Proposal not found.")
    return proposal


def client_of(proposal):
    return proposal.client or (proposal.lead.client if proposal.lead else None)


def documents_of(membership, proposal):
    return proposal.documents.filter(kind__in=allowed_kinds(membership)).select_related("sent_by", "recorded_by")


def document_of(membership, pk):
    """A document of the agency, of a kind this person may see. Anything else does not exist for them."""
    document = ProposalDocument.objects.filter(
        organization=membership.organization, kind__in=allowed_kinds(membership), pk=pk,
    ).select_related("proposal__client", "proposal__lead__client", "organization").first()
    if document is None:
        raise NotFound("Document not found.")
    return document


def _values(proposal):
    client = client_of(proposal)
    values = {
        "client": client.name if client else (proposal.lead.name if proposal.lead else ""),
        "agency": proposal.organization.name,
        "title": proposal.title,
        "amount": proposal.amount_display,
        "date": date_format(company_today(proposal.organization), "DATE_FORMAT"),
    }
    if client:
        values.update(legal_name=client.legal_name, cnpj=client.cnpj, address=client.address)
    values["contact"] = (client.contact_name if client else "") or (proposal.lead.contact if proposal.lead else "")
    return {key: value for key, value in values.items() if value}


def _fill(sections, proposal):
    """Known values go in. A value we do not have stays as {placeholder}, so nobody sends a made-up one."""
    values = _values(proposal)
    return {
        key: _PLACEHOLDER.sub(lambda found: values.get(found[0][1:-1], found[0]), text)
        for key, text in sections.items()
    }


def open_placeholders(document):
    found = [name for text in document.sections.values() for name in _PLACEHOLDER.findall(text)]
    return list(dict.fromkeys(found))


@transaction.atomic
def start_version(membership, proposal, kind, template=None):
    """The next version: from a template, or a copy of the last one. One draft at a time."""
    _require_kind(membership, kind)
    proposal = Proposal.objects.select_for_update().get(pk=proposal.pk)
    last = proposal.documents.filter(kind=kind).first()
    if last is not None and last.is_draft:
        raise DomainError("There is already a draft. Finish it first.")
    if template is not None:
        if template.kind != kind:
            raise DomainError("This template is for another type of document.")
        if not template.is_ready:
            raise DomainError("A legal professional must review this contract template before it is used.")
        sections = _fill(template.sections, proposal)
    elif last is not None:
        sections = last.sections
    elif kind == CONTRACT:
        raise DomainError("Choose a contract template.")
    else:
        sections = _fill({"pricing": "{amount}"}, proposal)
    document = ProposalDocument.objects.create(
        organization=proposal.organization, proposal=proposal, kind=kind, number=last.number + 1 if last else 1,
        sections=sections, created_by=membership.user,
    )
    _audit(membership, "proposal.document_created", document, kind=kind, version=document.number)
    return document


def _locked(membership, document):
    _require_kind(membership, document.kind)
    return ProposalDocument.objects.select_for_update().get(pk=document.pk)


@transaction.atomic
def save_draft(membership, document, given):
    document = _locked(membership, document)
    if not document.is_draft:
        raise DomainError("This version was sent and cannot change. Start a new version.")
    document.sections = _clean_sections(document.kind, given)
    document.save(update_fields=["sections", "updated_at"])
    return document


@transaction.atomic
def record_sent(membership, document, on, *, in_portal=False):
    """A person says they sent it. From here the text never changes."""
    document = _locked(membership, document)
    if not document.is_draft:
        raise DomainError("This version was already sent.")
    if not document.sections:
        raise DomainError("Write the text before sending it.")
    missing = open_placeholders(document)
    if missing:
        raise DomainError("Fill in what is missing in the text: {missing}", missing=", ".join(missing))
    if on is None or on > company_today(membership.organization):
        raise DomainError("Enter the date it was sent, up to today.")
    if in_portal and client_of(document.proposal) is None:
        raise DomainError("Only a client has a portal. Link the proposal to a client first.")
    document.sent_on, document.sent_by, document.in_portal = on, membership.user, bool(in_portal)
    document.save(update_fields=["sent_on", "sent_by", "in_portal", "updated_at"])
    if document.kind == PROPOSAL:
        _set_status(document.proposal, ProposalStatus.SENT.value)
    _audit(membership, "proposal.document_sent", document, kind=document.kind, version=document.number,
           on=on.isoformat(), in_portal=document.in_portal)
    return document


@transaction.atomic
def record_answer(membership, document, *, accepted, name, on, signed_url=""):
    """What the other side answered: who, when, and for a contract the link to the signed PDF (D-07, D-106)."""
    document = _locked(membership, document)
    if document.is_draft:
        raise DomainError("Record that it was sent first.")
    if document.accepted is not None:
        raise DomainError("The answer to this version was already recorded.")
    name, signed_url = (name or "").strip(), (signed_url or "").strip()
    if not name:
        raise DomainError("Enter the name of the person who answered.")
    if on is None or not document.sent_on <= on <= company_today(membership.organization):
        raise DomainError("Enter the date of the answer, between the day it was sent and today.")
    if signed_url:
        try:
            URLValidator(schemes=["http", "https"])(signed_url)
        except ValidationError:
            raise DomainError("Enter a valid web address for the signed PDF.") from None
    document.accepted, document.answered_by, document.answered_on = bool(accepted), name[:160], on
    document.signed_url = signed_url[:500] if accepted else ""
    document.recorded_by = membership.user
    document.save(update_fields=[
        "accepted", "answered_by", "answered_on", "signed_url", "recorded_by", "updated_at"])
    if document.kind == PROPOSAL:
        _set_status(document.proposal, (ProposalStatus.ACCEPTED if accepted else ProposalStatus.REJECTED).value)
    _audit(membership, "proposal.document_answered", document, kind=document.kind, version=document.number,
           accepted=document.accepted, on=on.isoformat())
    return document


def _set_status(proposal, status):
    proposal.status = status
    proposal.save(update_fields=["status", "updated_at"])


# --- the client portal -----------------------------------------------------------------------------------------------


def portal_documents(membership):
    """What the client may read: sent, and put in the portal by the team, for the person's own brands."""
    require_capability(membership, Capability.ACCESS_PORTAL)
    clients = visible_clients(membership)
    return ProposalDocument.objects.filter(
        Q(proposal__client__in=clients) | Q(proposal__client__isnull=True, proposal__lead__client__in=clients),
        organization=membership.organization, in_portal=True, sent_on__isnull=False,
    ).select_related("proposal", "organization").order_by("-sent_on", "kind", "-number")


def sections_to_read(document):
    return [(label, document.sections[key]) for key, label in SECTIONS[document.kind] if document.sections.get(key)]
