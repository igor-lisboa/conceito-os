"""Recurring entries (DLV-072; FIN-014, FIN-015; D-68; D-156 answers A, B and C).

"Repeats?" creates one entry per period from the first due date to the end of next year (D-196). When a new year starts,
`extend_repeats` adds the year after it. The day rule is one of:
- A. every 1, 2, 3, 4 or 12 months: the day of the month is kept; a day after the month's last day falls on the last
  day (FIN-014);
- B. weekly: a chosen day of the week (0 = Monday ... 6 = Sunday). The first entry is the first such day on or after
  the typed due date (Claude's call);
- C. the same frequencies as A: the n-th business day of the month, from the holiday calendar of the organization's
  business-day countries (CAL-043). A month with fewer business days uses its last one.
A yearly repeat also has its month (D-195). Its first entry is the first such day on or after the typed due date.

Every entry of the series can be edited on its own, or together with the future pending ones of the series (DLV-072).
"Stop repeating" removes the series' future pending entries; paid entries are never deleted (FIN-015, DAT-007).
"""

import calendar
from datetime import date, timedelta

from django.db import transaction

from apps.accounts.permissions import Capability, require_capability
from apps.core.audit import record_event
from apps.core.exceptions import DomainError
from apps.core.timezones import company_today
from apps.holidays.business_days import has_holidays, nth_business_day

from .entries import create_entry, scoped_entry
from .models import EntryStatus, FinanceEntry, RecurringFrequency, RecurringSeries, SeriesKind
from .preferences import business_day_countries

SERIES_CREATED = "finance.series_created"
SERIES_STOPPED = "finance.series_stopped"
SERIES_EXTENDED = "finance.series_extended"
ENTRIES_UPDATED_FROM = "finance.entries_updated_from"

FREQUENCY_MONTHS = {
    RecurringFrequency.MONTHLY.value: 1,
    RecurringFrequency.BIMONTHLY.value: 2,
    RecurringFrequency.QUARTERLY.value: 3,
    RecurringFrequency.FOUR_MONTHLY.value: 4,
    RecurringFrequency.YEARLY.value: 12,
}
WEEKLY = RecurringFrequency.WEEKLY.value
YEARLY = RecurringFrequency.YEARLY.value
MAX_BUSINESS_DAY = 23
MAX_YEARS_BACK = 5  # a mistyped year would create hundreds of entries


def add_months(day, months):
    """The date `months` after `day`; a day past the end of the month falls on the last day (FIN-014)."""
    index = day.year * 12 + (day.month - 1) + months
    year, month_index = divmod(index, 12)
    month = month_index + 1
    last = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last))


def _weekly_dates(first_due, until, weekday):
    if weekday is None or not 0 <= weekday <= 6:
        raise DomainError("Choose a day of the week.")
    day = first_due + timedelta(days=(weekday - first_due.weekday()) % 7)
    dates = []
    while day <= until:
        dates.append(day)
        day += timedelta(days=7)
    return dates


def occurrence_dates(first_due, day_of_month, frequency, *, until, business_day=None, weekday=None, month=None,
                     countries=()):
    """The due dates of a series from its first due date to `until`, that day included (FIN-014, D-156, D-196).

    Weekly: `weekday` (day_of_month is not used). The others: `business_day`, the n-th business day of the countries, or
    `day_of_month`, clamped to the month's last day. The first entry is the typed due date, except for a yearly one: it
    is the first such day of `month` (the due date's month when empty) on or after the due date.
    """
    if frequency not in [*FREQUENCY_MONTHS, WEEKLY]:
        raise DomainError("Unknown frequency.")
    if frequency == WEEKLY:
        return _weekly_dates(first_due, until, weekday)
    if business_day is not None:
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

    if frequency == YEARLY:
        month = month or first_due.month
        if not 1 <= month <= 12:
            raise DomainError("Choose a month of the year.")
        candidates = [candidate_for(year, month) for year in range(first_due.year, until.year + 1)]
        return [day for day in candidates if first_due <= day <= until]

    dates = [first_due]
    month_start = first_due.replace(day=1)
    step = FREQUENCY_MONTHS[frequency]
    k = 1
    while (shifted := add_months(month_start, k * step)) <= until:
        candidate = candidate_for(shifted.year, shifted.month)
        if first_due < candidate <= until:
            dates.append(candidate)
        k += 1
    return dates


def end_of_next_year(year):
    return date(year + 1, 12, 31)


def _fill_limit(countries, first_year, until):
    """`until`, or the end of the last year whose holidays are imported, when a business-day rule needs them."""
    year = first_year
    while year < until.year and all(has_holidays(code, year + 1) for code in countries):
        year += 1
    return until if year >= until.year else date(year, 12, 31)


@transaction.atomic
def create_recurring(membership, *, due_date, frequency, day_of_month=None, business_day=None, weekday=None,
                     month=None, **entry_values):
    """Create the series and its entries up to the end of next year (FIN-014, D-196). One day rule is stored."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    this_year = company_today(membership.organization).year
    if due_date.year < this_year - MAX_YEARS_BACK:
        raise DomainError("A repeating entry cannot start more than 5 years ago.")
    weekly = frequency == WEEKLY
    if weekly:
        business_day = None
        day_of_month = None
    elif business_day is not None:
        day_of_month = None
    countries = business_day_countries(membership.organization) if business_day is not None else ()
    until = _fill_limit(countries, due_date.year, end_of_next_year(max(this_year, due_date.year)))
    dates = occurrence_dates(
        due_date, day_of_month, frequency, until=until, business_day=business_day, weekday=weekday, month=month,
        countries=countries,
    )
    if not dates:  # the first day falls in a year whose holidays are not imported yet
        raise DomainError("No holidays are imported for this country and year.")
    series = RecurringSeries.objects.create(
        organization=membership.organization,
        day_of_month=day_of_month,
        business_day=business_day,
        weekday=weekday if weekly else None,
        month=(month or due_date.month) if frequency == YEARLY else None,
        frequency=frequency,
        starts_on=due_date,
        filled_until=until,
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


def extend_repeats(membership):
    """Fill every live series up to the end of next year; return True when one still waits for holidays (D-196).

    The Finance pages call it, so each new year is filled the first time the owner opens Finance in it. Doing it again
    changes nothing. Client fees are filled by `client_fee.extend_fees` (FIN-016). A series of an archived client
    waits.
    """
    require_capability(membership, Capability.MANAGE_FINANCE)
    organization = membership.organization
    until = end_of_next_year(company_today(organization).year)
    behind = RecurringSeries.objects.filter(
        organization=organization, kind=SeriesKind.MANUAL.value, stopped=False, filled_until__lt=until
    )
    waiting = False
    for series_pk in list(behind.values_list("pk", flat=True)):
        waiting = _extend(behind, series_pk, until) or waiting
    return waiting


@transaction.atomic
def _extend(behind, series_pk, until):
    """Add the missing entries of one series, as copies of its latest entry. True when it waits for holidays."""
    # The lock and the second look at `filled_until` keep two pages opened together from adding the entries twice.
    series = behind.select_for_update().filter(pk=series_pk).first()
    if series is None:
        return False
    latest = FinanceEntry.objects.filter(series=series).select_related("client").order_by("-due_date").first()
    if latest is None:  # every entry was deleted: there is nothing left to repeat
        series.stopped = True
        series.save(update_fields=["stopped"])
        return False
    if latest.client is not None and latest.client.archived_at is not None:
        return False
    countries = business_day_countries(series.organization) if series.business_day is not None else ()
    limit = _fill_limit(countries, series.filled_until.year, until)
    if limit > series.filled_until:
        days = occurrence_dates(
            series.starts_on, series.day_of_month, series.frequency, until=limit, business_day=series.business_day,
            weekday=series.weekday, month=series.month, countries=countries,
        )
        new_days = [day for day in days if day > series.filled_until]
        FinanceEntry.objects.bulk_create([
            FinanceEntry(
                organization=series.organization, series=series, due_date=day, description=latest.description,
                type=latest.type, category_id=latest.category_id, amount=latest.amount, currency=latest.currency,
                client=latest.client, notes=latest.notes,
            )
            for day in new_days
        ])
        series.filled_until = limit
        series.save(update_fields=["filled_until"])
        record_event(
            organization=series.organization, actor=None, action=SERIES_EXTENDED, entity=series,
            metadata={"entries": len(new_days), "until": limit.isoformat()},
        )
    return limit < until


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
    # An entry on an invoice keeps its values (FIN-031).
    for other in series_future_pending(entry).filter(invoice__isnull=True).exclude(pk=entry.pk):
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
    """Delete the series' future pending entries after this one, and add no more (FIN-015). Paid entries stay."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    entry = scoped_entry(membership, entry_pk)
    if entry.series_id is None:
        raise DomainError("This entry does not repeat.")
    future = FinanceEntry.objects.filter(
        organization_id=entry.organization_id,
        series_id=entry.series_id,
        due_date__gt=entry.due_date,
        status=EntryStatus.PENDING.value,
        invoice__isnull=True,
    )
    removed = 0
    future.update(fee_month=None)  # a stopped fee no longer holds its months: saving the fee again fills them
    for other in future:
        other.delete()  # soft delete (DAT-007)
        removed += 1
    RecurringSeries.objects.filter(pk=entry.series_id).update(stopped=True)
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=SERIES_STOPPED,
        entity=entry.series,
        metadata={"from_entry": str(entry.pk), "removed": removed},
    )
    return removed

