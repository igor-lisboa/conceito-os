"""Turning a won lead into a client (DLV-061; CRM-008, ONB-008; D-74).

A lead in the "Contract signed" column is converted into a client with the lead's data. The client is created
by the clients service, so the rules for creating a client (and the onboarding that starts with it, ONB-017)
apply unchanged. Only people who may create clients can convert (PROPOSAL in CRM-008).
"""

from django.db import transaction

from apps.accounts.permissions import Capability, require_capability
from apps.clients.services import create_client
from apps.core.audit import record_event
from apps.core.exceptions import DomainError, NotFound

from .models import LeadStage

LEAD_CONVERTED = "lead.converted"


@transaction.atomic
def convert_lead(membership, lead):
    require_capability(membership, Capability.MANAGE_CRM)
    if lead.organization_id != membership.organization_id:
        raise NotFound("Lead not found.")
    require_capability(membership, Capability.CREATE_CLIENT)
    if lead.is_anonymized:
        raise DomainError("An anonymized lead cannot be converted.")
    if lead.client_id is not None:
        raise DomainError("This lead already has a client.")
    if lead.stage != LeadStage.CLOSED.value:
        raise DomainError("Move the lead to Contract signed first.")

    client = create_client(membership, name=lead.name, contact_name=lead.contact)
    lead.client = client
    lead.save(update_fields=["client", "updated_at"])
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=LEAD_CONVERTED,
        entity=lead,
        metadata={"client": str(client.pk)},
    )
    return client
