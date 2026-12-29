"""Recurring entries (DLV-072; FIN-014, FIN-015; D-68; D-156 answers A, B and C).

"Repeats?" creates one entry per period inside the 12 months that start at the first due date. The day rule is one of:
- A. monthly, quarterly or yearly: the day of the month is kept; a day after the month's last day falls on the last
  day (FIN-014);
- B. weekly: a chosen day of the week (0 = Monday ... 6 = Sunday). The first entry is the first such day on or after
  the typed due date (Claude's call);
- C. monthly only: the n-th business day of the month, from the holiday calendar of the organization's business-day
  country (CAL-043). A month with fewer business days uses its last one.

Every entry of the series can be edited on its own, or together with the future pending ones of the series (DLV-072).
"Stop repeating" removes the series' future pending entries; paid entries are never deleted (FIN-015, DAT-007).
"""

import calendar
from datetime import date, timedelta

from django.db import transaction

from apps.accounts.permissions import Capability, require_capability
from apps.core.audit import record_event
from apps.core.exceptions import DomainError
from apps.holidays.business_days import nth_business_day

from .entries import create_entry, scoped_entry
from .models import EntryStatus, FinanceEntry, RecurringFrequency, RecurringSeries
from .preferences import business_day_countries

SERIES_CREATED = "finance.series_created"
SERIES_STOPPED = "finance.series_stopped"
ENTRIES_UPDATED_FROM = "finance.entries_updated_from"

FREQUENCY_MONTHS = {
    RecurringFrequency.MONTHLY.value: 1,
    RecurringFrequency.QUARTERLY.value: 3,
    RecurringFrequency.YEARLY.value: 12,
}
WEEKLY = RecurringFrequency.WEEKLY.value
MAX_BUSINESS_DAY = 23


def add_months(day, months):
    """The date `months` after `day`; a day past the end of the month falls on the last day (FIN-014)."""
    index = day.year * 12 + (day.month - 1) + months
    year, month_index = divmod(index, 12)
    month = month_index + 1
    last = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last))


def _weekly_dates(first_due, window_end, weekday):
    if weekday is None or not 0 <= weekday <= 6:
        raise DomainError("Choose a day of the week.")
    day = first_due + timedelta(days=(weekday - first_due.weekday()) % 7)
    dates = []
    while day < window_end:
        dates.append(day)
        day += timedelta(days=7)
    return dates


def occurrence_dates(first_due, day_of_month, frequency, *, business_day=None, weekday=None, countries=()):
    """The due dates of a series inside its 12-month window (FIN-014, D-156).

    Weekly: `weekday` (day_of_month is not used). Monthly with `business_day`: the n-th business day of the country
    (the only monthly business-day rule; quarterly and yearly keep the day of the month). Otherwise `day_of_month`,
    clamped to the month's last day. The first entry of a monthly series is the typed due date.
    """
    if frequency not in [*FREQUENCY_MONTHS, WEEKLY]:
        raise DomainError("Unknown frequency.")
    window_end = add_months(first_due, 12)
    if frequency == WEEKLY:
        return _weekly_dates(first_due, window_end, weekday)
    if business_day is not None:
        if frequency != RecurringFrequency.MONTHLY.value:
            raise DomainError("A business day can only repeat monthly.")
        if not 1 <= business_day <= MAX_BUSINESS_DAY:
            raise DomainError("Enter a business day between 1 and 23.")

        def candidate_for(year, month):
            return nth_business_day(countries, year, month, business_day)
    else:
        if not 1 <= (day_of_month or 0) <= 31:
            raise DomainError("Enter a day between 1 and 31.")

        def candidate_for(year, month):
            last = calendar.monthrange(year, month)[1]
            return date(year, month, min(day_of_month, last))

    first_month_start = first_due.replace(day=1)
    step = FREQUENCY_MONTHS[frequency]
    dates = [first_due]
    k = 1
    while True:
        shifted = add_months(first_month_start, k * step)
        candidate = candidate_for(shifted.year, shifted.month)
        if candidate >= window_end:
            break
        if candidate > first_due:
            dates.append(candidate)
        k += 1
    return dates


@transaction.atomic
def create_recurring(membership, *, due_date, frequency, day_of_month=None, business_day=None, weekday=None,
                     **entry_values):
    """Create the series and its entries for the next 12 months (FIN-014, D-156). One day rule is stored."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    weekly = frequency == WEEKLY
    if weekly:
        business_day = None
        day_of_month = None
    elif business_day is not None:
        day_of_month = None
    countries = business_day_countries(membership.organization) if business_day is not None else ()
    dates = occurrence_dates(
        due_date, day_of_month, frequency, business_day=business_day, weekday=weekday, countries=countries,
    )
    series = RecurringSeries.objects.create(
        organization=membership.organization,
        day_of_month=day_of_month,
        business_day=business_day,
        weekday=weekday if weekly else None,
        frequency=frequency,
        starts_on=due_date,
    )
    created = []
    for entry_due in dates:
        created.append(create_entry(membership, due_date=entry_due, **entry_values, series=series))
    rule = "weekday" if weekly else ("business_day" if business_day is not None else "day_of_month")
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=SERIES_CREATED,
        entity=series,
        metadata={"frequency": frequency, "rule": rule, "entries": len(created)},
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
        if any(name in fields and getattr(other, name) != fields[name] for name in ("amount", "currency")):
            other.edited_by_hand = True  # a later change of the client's fee leaves it as it is (FIN-017)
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
    future.update(fee_month=None)  # a stopped fee no longer holds its months: saving the fee again fills them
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

