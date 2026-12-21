"""Recurring entries (DLV-072; FIN-014, FIN-015; D-68).

"Repeats?" creates one entry per period inside the 12 months that start at the first due date. The day of the month
is kept; a day after the month's last day falls on the last day (FIN-014). Every entry of the series can be edited on
its own, or together with the future pending ones of the series (DLV-072). "Stop repeating" removes the series'
future pending entries; paid entries are never deleted (FIN-015, DAT-007).
"""

import calendar
from datetime import date

from django.db import transaction

from apps.accounts.permissions import Capability, require_capability
from apps.core.audit import record_event
from apps.core.exceptions import DomainError

from .entries import create_entry, scoped_entry
from .models import EntryStatus, FinanceEntry, RecurringFrequency, RecurringSeries

SERIES_CREATED = "finance.series_created"
SERIES_STOPPED = "finance.series_stopped"
ENTRIES_UPDATED_FROM = "finance.entries_updated_from"

FREQUENCY_MONTHS = {
    RecurringFrequency.MONTHLY.value: 1,
    RecurringFrequency.QUARTERLY.value: 3,
    RecurringFrequency.YEARLY.value: 12,
}


def add_months(day, months):
    """The date `months` after `day`; a day past the end of the month falls on the last day (FIN-014)."""
    index = day.year * 12 + (day.month - 1) + months
    year, month_index = divmod(index, 12)
    month = month_index + 1
    last = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last))


def occurrence_dates(first_due, day_of_month, frequency):
    """The due dates of a series. The first is the typed due date; the others keep `day_of_month`, clamped."""
    if frequency not in FREQUENCY_MONTHS:
        raise DomainError("Unknown frequency.")
    if not 1 <= day_of_month <= 31:
        raise DomainError("Enter a day between 1 and 31.")
    step = FREQUENCY_MONTHS[frequency]
    window_end = add_months(first_due, 12)
    dates = [first_due]
    anchor = first_due.replace(day=1)
    k = 1
    while True:
        months = k * step
        candidate_month = add_months(anchor, months)
        last = calendar.monthrange(candidate_month.year, candidate_month.month)[1]
        candidate = date(candidate_month.year, candidate_month.month, min(day_of_month, last))
        if candidate >= window_end:
            break
        if candidate > first_due:
            dates.append(candidate)
        k += 1
    return dates


@transaction.atomic
def create_recurring(membership, *, due_date, day_of_month, frequency, **entry_values):
    """Create the series and its entries for the next 12 months (FIN-014). The first entry is the typed one."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    dates = occurrence_dates(due_date, day_of_month, frequency)
    series = RecurringSeries.objects.create(
        organization=membership.organization,
        day_of_month=day_of_month,
        frequency=frequency,
        starts_on=due_date,
    )
    created = []
    for entry_due in dates:
        created.append(create_entry(membership, due_date=entry_due, **entry_values, series=series))
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=SERIES_CREATED,
        entity=series,
        metadata={"frequency": frequency, "day_of_month": day_of_month, "entries": len(created)},
    )
    return created


def series_future_pending(entry):
    """The pending entries of the same series due on or after this one, this one included."""
    return FinanceEntry.objects.filter(
        organization_id=entry.organization_id,
        series_id=entry.series_id,
        due_date__gte=entry.due_date,
        status=EntryStatus.PENDING.value,
    )


@transaction.atomic
def update_future(membership, entry_pk, fields):
    """Apply the same values to this entry and the future pending ones of its series (DLV-072).

    Paid entries never change (FIN-017). `fields` are the editable values of an entry, without status.
    """
    require_capability(membership, Capability.MANAGE_FINANCE)
    entry = scoped_entry(membership, entry_pk)
    if entry.series_id is None:
        raise DomainError("This entry does not repeat.")
    count = 0
    for other in series_future_pending(entry).exclude(pk=entry.pk):
        for name, value in fields.items():
            setattr(other, name, value)
        other.save()
        count += 1
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=ENTRIES_UPDATED_FROM,
        entity=entry.series,
        metadata={"from_entry": str(entry.pk), "others": count},
    )
    return count


@transaction.atomic
def stop_repeating(membership, entry_pk):
    """Delete the series' future pending entries after this one. Paid entries stay (FIN-015)."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    entry = scoped_entry(membership, entry_pk)
    if entry.series_id is None:
        raise DomainError("This entry does not repeat.")
    future = FinanceEntry.objects.filter(
        organization_id=entry.organization_id,
        series_id=entry.series_id,
        due_date__gt=entry.due_date,
        status=EntryStatus.PENDING.value,
    )
    removed = 0
    for other in future:
        other.delete()  # soft delete (DAT-007)
        removed += 1
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=SERIES_STOPPED,
        entity=entry.series,
        metadata={"from_entry": str(entry.pk), "removed": removed},
    )
    return removed

