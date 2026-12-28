from apps.accounts.permissions import Capability, has_capability
from apps.accounts.roles import Role
from apps.clients.queries import visible_clients

from .models import Task


def visible_tasks(membership):
    """Tasks this person may see. Deleted tasks are never in this list (D-137).

    - a task linked to a client follows that client's visibility;
    - a task with no client is visible to owners and account managers only.
    A task linked to a lead is visible to whoever can see the task; the lead itself is shown to all of them (D-131, 9B).
    """
    return _scoped(membership, Task.objects.filter(organization=membership.organization))


def deleted_tasks(membership):
    """The deleted tasks this person may see, for the Deleted page and restore (D-137). Only owners and managers
    get this list; the view checks the capability."""
    return _scoped(membership, Task.all_objects.filter(organization=membership.organization, deleted_at__isnull=False))


def _scoped(membership, queryset):
    if has_capability(membership, Capability.SEE_ALL_CLIENTS):
        return queryset

    allowed_clients = visible_clients(membership)
    with_client = queryset.filter(client__in=allowed_clients)
    if membership.role == Role.ACCOUNT_MANAGER.value:
        return with_client | queryset.filter(client__isnull=True)
    return with_client
