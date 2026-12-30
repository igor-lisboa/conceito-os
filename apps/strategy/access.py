"""Who may work here (role matrix, "Create/edit strategies"): the people who edit the briefing, on their clients."""

from apps.accounts.permissions import Capability, require_capability
from apps.clients.queries import visible_clients
from apps.core.audit import record_event
from apps.core.exceptions import NotFound


def require_client(membership, client, capability=Capability.EDIT_BRIEFING):
    require_capability(membership, capability)
    if not visible_clients(membership).filter(pk=client.pk).exists():
        raise NotFound("Client not found.")


def audit(membership, action, entity, **metadata):
    record_event(organization=membership.organization, actor=membership.user, action=action, entity=entity,
                 metadata=metadata)
