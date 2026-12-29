from django.core.exceptions import ValidationError

from apps.accounts.models import Membership
from apps.accounts.permissions import Capability, has_capability
from apps.accounts.roles import Role

from .models import Client


def approvers(client):
    """The people who can approve this client's content: active end-client members with access (CLI-012).

    Removed people and removed access do not count.
    """
    return Membership.objects.filter(
        organization_id=client.organization_id,
        role=Role.CLIENT.value,
        client_accesses__client=client,
        client_accesses__deleted_at__isnull=True,
    ).distinct()


def visible_clients(membership, *, include_archived=False):
    """Clients this membership is allowed to see.

    Every query about clients must start from here, so the rule is written once:
    - always limited to the membership's organization (tenant isolation)
    - archived clients are hidden unless asked for
    - owners see all clients of their organization
    - everyone else sees only the clients they were granted
    """
    queryset = Client.objects.filter(organization=membership.organization)
    if not include_archived:
        queryset = queryset.filter(archived_at__isnull=True)
    if has_capability(membership, Capability.SEE_ALL_CLIENTS):
        return queryset
    # Revoked access is soft-deleted: it must not count (AUTH-012 / team removal).
    return queryset.filter(accesses__membership=membership, accesses__deleted_at__isnull=True)


def pick(queryset, pk):
    """The row of the queryset with this id, or None: no id, a malformed id, or a row outside the queryset."""
    if not pk:
        return None
    try:
        return queryset.filter(pk=pk).first()
    except (ValueError, ValidationError):
        return None


def client_from_query(request, name="client"):
    """The client named in the address, only when this person may see it (SEC-017)."""
    return pick(visible_clients(request.membership), request.GET.get(name))
