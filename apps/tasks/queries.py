from django.db.models import Q

from apps.accounts.permissions import Capability, has_capability
from apps.accounts.roles import Role
from apps.clients.queries import visible_clients

from .models import Task


def visible_tasks(membership):
    """Tasks this person may see. Deleted tasks are never in this list (D-137).

    - a task linked to a client follows that client's visibility;
    - a freelancer sees only their own tasks: the ones given to them or created by them (PRM matrix, D-72, D-188),
      with or without a client;
    - a task with no client is visible to owners, account managers and creatives (D-190). One linked to a
      lead stays out for a creative without CRM access, unless it is their own;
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
    own = Q(owner=membership.user_id) | Q(created_by=membership.user_id)
    if membership.role == Role.FREELANCER.value:
        return queryset.filter(own, Q(client__in=allowed_clients) | Q(client__isnull=True))
    agency = queryset.filter(client__isnull=True)
    if membership.role == Role.CREATIVE.value and not has_capability(membership, Capability.MANAGE_CRM):
        agency = agency.filter(Q(lead__isnull=True) | own)
    return with_client | agency
