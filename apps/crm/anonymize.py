"""Anonymize a lead on request (DAT-011, D-17): the record stays, the personal fields go.

A lead is a prospect, so its name, contact details, notes and rationale are personal data. They are
replaced by a marker; the stage, source and dates stay, so the pipeline history is kept.

The lead's tasks are free text about the same person (the next action became a task, CRM-018), so their title and
notes go too, deleted tasks included. A proposal keeps its title and value, without the person's name. So do its texts
(D-201), unless the lead became a client: then they are the client's documents.
"""

import re

from django.db import transaction
from django.utils import timezone

from apps.accounts.permissions import Capability, require_capability
from apps.core.audit import record_event
from apps.core.exceptions import DomainError
from apps.tasks.models import Task

from .models import ANONYMIZED_NAME

LEAD_ANONYMIZED = "lead.anonymized"


@transaction.atomic
def anonymize_lead(membership, lead):
    require_capability(membership, Capability.MANAGE_CRM)
    if lead.organization_id != membership.organization_id:
        raise DomainError("This lead belongs to another organization.")
    if lead.is_anonymized:
        return lead  # already anonymized

    _clear_related_text(lead)
    lead.name = ANONYMIZED_NAME
    lead.contact = ""
    lead.notes = ""
    lead.next_action = ""
    lead.next_action_date = None
    lead.rationale = ""
    lead.decline_reason = ""
    lead.drafts.all().delete()  # each one quotes the rationale
    lead.anonymized_at = timezone.now()
    lead.save(
        update_fields=[
            "name", "contact", "notes", "next_action", "next_action_date", "rationale", "decline_reason",
            "anonymized_at", "updated_at",
        ]
    )
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=LEAD_ANONYMIZED,
        entity=lead,
        metadata={"stage": lead.stage},
    )
    return lead


def _clear_related_text(lead):
    Task.all_objects.filter(lead=lead).update(title=ANONYMIZED_NAME, notes="")
    for proposal in lead.proposals.all():
        title = re.sub(re.escape(lead.name), ANONYMIZED_NAME, proposal.title, flags=re.IGNORECASE)
        if title != proposal.title:
            proposal.title = title[:160]
            proposal.save(update_fields=["title", "updated_at"])
        if lead.client_id is None and proposal.client_id is None:
            _clear_documents(lead, proposal)


def _clear_documents(lead, proposal):
    for document in proposal.documents.all():
        for personal in filter(None, (lead.name, lead.contact)):
            document.sections = {
                key: re.sub(re.escape(personal), ANONYMIZED_NAME, text, flags=re.IGNORECASE)
                for key, text in document.sections.items()
            }
        document.answered_by = ANONYMIZED_NAME if document.answered_by else ""
        document.signed_url = ""  # the signed file names the person
        document.save(update_fields=["sections", "answered_by", "signed_url", "updated_at"])
