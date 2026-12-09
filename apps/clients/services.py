from django.db import transaction
from django.utils import timezone

from apps.accounts.permissions import Capability, require_capability
from apps.core.audit import record_event
from apps.core.exceptions import DomainError, NotFound

from .models import Client, ClientAccess, ClientBriefing
from .queries import visible_clients

CLIENT_CREATED = "client.created"
CLIENT_UPDATED = "client.updated"
BRIEFING_UPDATED = "briefing.updated"


def _ensure_unique_name(organization, name, *, exclude_pk=None):
    taken = Client.objects.filter(organization=organization, name=name)
    if exclude_pk is not None:
        taken = taken.exclude(pk=exclude_pk)
    if taken.exists():
        raise DomainError("A client with this name already exists.")


@transaction.atomic
def update_client(membership, client, *, name, client_approval_required):
    """Change a client's name or its approval setting (CLI-010). Changes are audited.

    Turning the approval off is allowed: content of that client then needs only the internal
    approval (PRO-014). Turning it on again puts it back under the client's approval.
    """
    require_capability(membership, Capability.CREATE_CLIENT)
    if not visible_clients(membership).filter(pk=client.pk).exists():
        raise NotFound("Client not found.")
    _ensure_unique_name(membership.organization, name, exclude_pk=client.pk)

    changes = {}
    if client.name != name:
        changes["name"] = {"from": client.name, "to": name}
    if client.client_approval_required != client_approval_required:
        changes["client_approval_required"] = {
            "from": client.client_approval_required,
            "to": client_approval_required,
        }
    if not changes:
        return client

    client.name = name
    client.client_approval_required = client_approval_required
    client.save(update_fields=["name", "client_approval_required"])
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=CLIENT_UPDATED,
        entity=client,
        metadata={"changes": changes},
    )
    return client


@transaction.atomic
def create_client(membership, *, name, client_approval_required=True):
    """Create a client and give the creator access to it, so they can see what they made."""
    require_capability(membership, Capability.CREATE_CLIENT)
    _ensure_unique_name(membership.organization, name)

    client = Client.objects.create(
        organization=membership.organization,
        name=name,
        client_approval_required=client_approval_required,
    )
    ClientAccess.objects.create(organization=membership.organization, client=client, membership=membership)
    ClientBriefing.objects.create(organization=membership.organization, client=client)

    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=CLIENT_CREATED,
        entity=client,
        metadata={"name": name},
    )
    return client


CLIENT_ARCHIVED = "client.archived"


@transaction.atomic
def archive_client(membership, client):
    """Hide a client from the lists and stop new content for it. Its history is kept."""
    require_capability(membership, Capability.ARCHIVE_CLIENT)
    if not visible_clients(membership).filter(pk=client.pk).exists():
        raise NotFound("Client not found.")
    if client.archived_at is not None:
        return client

    client.archived_at = timezone.now()
    client.save(update_fields=["archived_at"])
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=CLIENT_ARCHIVED,
        entity=client,
        metadata={},
    )
    return client


@transaction.atomic
def update_briefing(membership, client, **fields):
    """Save briefing answers. `fields` must be names of ClientBriefing text fields."""
    require_capability(membership, Capability.EDIT_BRIEFING)
    if not visible_clients(membership).filter(pk=client.pk).exists():
        raise NotFound("Client not found.")

    briefing = client.briefing
    for name, value in fields.items():
        setattr(briefing, name, value)
    briefing.save()

    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=BRIEFING_UPDATED,
        entity=briefing,
        metadata={"fields": sorted(fields)},
    )
    return briefing
