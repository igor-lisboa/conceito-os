"""Hours the team spends per client (DLV-205; FIN-001, FIN-032, D-203).

Everyone in the team writes their own hours, for the clients they can see. Nobody sees another person's hours here;
the owner sees them, with the cost, on the margin pages.
"""

from django.db import transaction
from django.db.models import Sum

from apps.accounts.admin_view import is_saved_membership
from apps.accounts.permissions import Capability, require_capability
from apps.clients.queries import pick, visible_clients
from apps.core.audit import record_event
from apps.core.exceptions import DomainError, Forbidden, NotFound
from apps.core.timezones import company_today

from .models import TimeEntry

DAY_MINUTES = 24 * 60


def _require_team(membership):
    require_capability(membership, Capability.ACCESS_INTERNAL)
    if not is_saved_membership(membership):  # a platform administrator looking at the company (D-49)
        raise Forbidden("Only a person of the team records hours.")


def my_hours(membership, first, last):
    require_capability(membership, Capability.ACCESS_INTERNAL)
    if not is_saved_membership(membership):
        return TimeEntry.objects.none()
    return TimeEntry.objects.filter(membership=membership, day__range=(first, last)).select_related("client")


def _minutes(hours, minutes):
    try:
        total = int(hours or 0) * 60 + int(minutes or 0)
    except ValueError:
        raise DomainError("Enter the time in hours and minutes.") from None
    if int(hours or 0) < 0 or not 0 <= int(minutes or 0) < 60 or not 0 < total <= DAY_MINUTES:
        raise DomainError("Enter the time in hours and minutes.")
    return total


@transaction.atomic
def add(membership, *, client_pk, day, hours, minutes, note=""):
    _require_team(membership)
    client = pick(visible_clients(membership), client_pk)
    if client is None:
        raise DomainError("Choose a client.")
    if day is None or day > company_today(membership.organization):
        raise DomainError("Enter the day, up to today.")
    spent = _minutes(hours, minutes)
    note = (note or "").strip()
    if len(note) > 200:
        raise DomainError("The note is too long: 200 characters at most.")
    that_day = TimeEntry.objects.filter(membership=membership, day=day).aggregate(total=Sum("minutes"))["total"] or 0
    if that_day + spent > DAY_MINUTES:
        raise DomainError("This day would have more than 24 hours.")
    entry = TimeEntry.objects.create(
        organization=membership.organization, client=client, membership=membership, day=day, minutes=spent, note=note)
    record_event(
        organization=membership.organization, actor=membership.user, action="time.recorded", entity=entry,
        metadata={"client": str(client.pk), "day": day.isoformat(), "minutes": spent},
    )
    return entry


@transaction.atomic
def delete(membership, entry_pk):
    """A person deletes only their own hours. The record is kept as deleted (DAT-007)."""
    _require_team(membership)
    entry = TimeEntry.objects.filter(membership=membership, pk=entry_pk).first()
    if entry is None:
        raise NotFound("Hours not found.")
    entry.delete()
    record_event(organization=membership.organization, actor=membership.user, action="time.deleted", entity=entry)
