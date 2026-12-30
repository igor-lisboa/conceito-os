"""A client's monthly fee becomes recurring income (DLV-073; FIN-016 to FIN-018, CLI-019, G-16; D-67).

The fee, its start date and its due day create one "Receita recorrente" entry per month, linked to the client and to
one client fee series, in the fee's own currency. Entries go up to the end of next year, and `extend_fees` adds
another year when one starts (D-197). Owner only (FIN-007): every rule checks MANAGE_FINANCE first.

- Fee change: the owner chooses the month from which pending entries take the new amount, currency or due date. Paid
  entries never change, and a pending entry the owner edited by hand is left as it is (FIN-017). A change cannot reach
  a past month.
- `fee_month` says which month an entry is for. An entry moved to another month, or deleted on its own by the owner,
  still holds its month, so the same fee is never created again.
- Client set inactive: the owner decides whether the client's future pending fee entries are removed. Paid entries
  are never deleted (FIN-018, G-16); removal is a soft delete (DAT-007).
"""

import calendar
from datetime import date, timedelta

from django.db import transaction

from apps.accounts.permissions import Capability, require_capability
from apps.core.audit import record_event
from apps.core.currency import Currency
from apps.core.exceptions import DomainError
from apps.core.timezones import company_today

from .entries import create_entry
from .models import (
    CategoryType,
    EntryStatus,
    FinanceCategory,
    FinanceEntry,
    RecurringFrequency,
    RecurringSeries,
    SeriesKind,
)
from .recurring import SERIES_EXTENDED, add_months, end_of_next_year
from .services import ensure_default_categories

FEE_CATEGORY_NAME = "Receita recorrente"
FEE_SERIES_CREATED = "finance.fee_series_created"
FEE_CHANGED = "finance.fee_changed"
FEE_ENTRIES_REMOVED = "finance.fee_entries_removed"

KEEP_FUTURE_FEE_ENTRIES = "keep"
REMOVE_FUTURE_FEE_ENTRIES = "remove"


def fee_is_complete(monthly_fee, starts_on, due_day):
    """A fee creates entries only with an amount, a start date and a due day (FIN-016)."""
    return bool(monthly_fee) and starts_on is not None and due_day is not None


def fee_series(membership, client):
    return RecurringSeries.objects.filter(
        organization=membership.organization, client=client, kind=SeriesKind.CLIENT_FEE.value
    ).first()


def fee_due_date(year, month, due_day):
    """The due date in one month; a due day past the month's end falls on the last day (FIN-014 rule)."""
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(due_day, last_day))


def _fee_category(membership):
    require_capability(membership, Capability.MANAGE_FINANCE)
    ensure_default_categories(membership)
    category = FinanceCategory.objects.filter(
        organization=membership.organization, type=CategoryType.INCOME.value, name=FEE_CATEGORY_NAME
    ).first()
    if category is None or category.is_archived:
        raise DomainError("Unarchive the category Receita recorrente to receive client fees.")
    return category


def _missing_months(series, first, until, starts_on, due_day):
    """[(month, due date)] with no fee entry yet, from the month of `first` to `until`, not before the start date."""
    existing = set(
        FinanceEntry.all_objects.filter(series=series, fee_month__isnull=False).values_list("fee_month", flat=True)
    )
    missing = []
    month = max(first, starts_on).replace(day=1)
    while month <= until:
        due = fee_due_date(month.year, month.month, due_day)
        if due >= starts_on and month not in existing:
            missing.append((month, due))
        month = add_months(month, 1)
    return missing


def _fee_description(client):
    return f"{FEE_CATEGORY_NAME}: {client.name}"


def _create_missing(membership, client, series, fee, currency, category, starts_on, due_day, today):
    """Create the fee entries from today's month (or the start month) to the end of next year (FIN-016, D-197)."""
    until = end_of_next_year(max(starts_on, today).year)
    missing = _missing_months(series, today, until, starts_on, due_day)
    for month, due in missing:
        create_entry(
            membership,
            description=_fee_description(client),
            entry_type=CategoryType.INCOME.value,
            category_pk=category.pk,
            amount=fee,
            currency=currency,
            due_date=due,
            client_pk=client.pk,
            series=series,
            fee_month=month,
        )
    series.filled_until = until
    series.stopped = False  # saving the fee starts it again
    series.save(update_fields=["filled_until", "stopped"])
    return len(missing)


def extend_fees(membership):
    """Fill the fee of every active client up to the end of next year (D-197). Doing it again changes nothing.

    The Finance pages call it, like `recurring.extend_repeats`. Skipped: archived clients, a fee that was cleared, and a
    fee whose repeats the owner stopped.
    """
    require_capability(membership, Capability.MANAGE_FINANCE)
    until = end_of_next_year(company_today(membership.organization).year)
    behind = RecurringSeries.objects.filter(
        organization=membership.organization, kind=SeriesKind.CLIENT_FEE.value, stopped=False,
        client__archived_at=None, filled_until__lt=until,
    )
    for series_pk in list(behind.values_list("pk", flat=True)):
        _extend_fee(series_pk, until)


@transaction.atomic
def _extend_fee(series_pk, until):
    # The lock and the second look keep two pages opened together from adding the entries twice.
    series = RecurringSeries.objects.select_for_update().filter(pk=series_pk, filled_until__lt=until).first()
    if series is None:
        return
    client = series.client
    if not fee_is_complete(client.monthly_fee, client.starts_on, client.due_day):
        return
    latest = FinanceEntry.all_objects.filter(series=series).order_by("-due_date").first()
    if latest is None:
        return
    missing = _missing_months(
        series, series.filled_until + timedelta(days=1), until, client.starts_on, client.due_day)
    FinanceEntry.objects.bulk_create([
        FinanceEntry(
            organization_id=series.organization_id, series=series, client=client, fee_month=month, due_date=due,
            description=_fee_description(client), type=CategoryType.INCOME.value, category_id=latest.category_id,
            amount=client.monthly_fee, currency=client.fee_currency,
        )
        for month, due in missing
    ])
    series.filled_until = until
    series.save(update_fields=["filled_until"])
    record_event(
        organization=series.organization, actor=None, action=SERIES_EXTENDED, entity=series,
        metadata={"entries": len(missing), "until": until.isoformat()},
    )


def _create_series(membership, client, fee, currency, category, starts_on, due_day, today):
    """The first save of a fee: the series and its entries (FIN-016)."""
    series = RecurringSeries.objects.create(
        organization=membership.organization,
        kind=SeriesKind.CLIENT_FEE.value,
        client=client,
        frequency=RecurringFrequency.MONTHLY.value,
        day_of_month=due_day,
        starts_on=starts_on,
    )
    created = _create_missing(membership, client, series, fee, currency, category, starts_on, due_day, today)
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=FEE_SERIES_CREATED,
        entity=series,
        metadata={"client": str(client.pk), "entries": created},
    )
    return created


def _change_pending(membership, series, fee, currency, due_day, first):
    """Pending entries from `first` on take the new amount, currency and due day (FIN-017).

    Paid entries and entries edited by hand stay.
    """
    series.day_of_month = due_day
    series.save(update_fields=["day_of_month"])
    pending = FinanceEntry.objects.filter(
        organization=membership.organization,
        series=series,
        status=EntryStatus.PENDING.value,
        due_date__gte=first,
        edited_by_hand=False,
        invoice__isnull=True,
    )
    updated = 0
    for entry in pending:
        entry.amount = fee
        entry.currency = currency
        entry.due_date = fee_due_date(entry.fee_month.year, entry.fee_month.month, due_day)
        entry.save(update_fields=["amount", "currency", "due_date", "updated_at"])
        updated += 1
    return updated


def hand_edited_fee_entries(membership, client, effective_month):
    """The pending fee entries from that month on that a fee change left as they were (FIN-017)."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    return FinanceEntry.objects.filter(
        organization=membership.organization,
        series=fee_series(membership, client),
        series__isnull=False,
        status=EntryStatus.PENDING.value,
        due_date__gte=date(effective_month.year, effective_month.month, 1),
        edited_by_hand=True,
    )


@transaction.atomic
def apply_client_fee(membership, client, *, old_fee, old_due_day, new_fee, new_starts_on, new_due_day,
                     old_currency=Currency.BRL.value, new_currency=Currency.BRL.value, effective_month=None):
    """Save the fee rule of a client into Finance (FIN-016, FIN-017).

    With no complete fee, nothing new is created and existing entries are left as they are.
    The first save creates the series and its entries. A change of amount, currency or due
    day needs `effective_month`: pending entries from that month on take the new values.
    """
    require_capability(membership, Capability.MANAGE_FINANCE)
    if not fee_is_complete(new_fee, new_starts_on, new_due_day):
        return 0
    today = company_today(membership.organization)
    category = _fee_category(membership)
    series = fee_series(membership, client)
    if series is None:
        return _create_series(membership, client, new_fee, new_currency, category, new_starts_on, new_due_day, today)

    changed = (new_fee, new_currency, new_due_day) != (old_fee, old_currency, old_due_day)
    updated = 0
    if changed:
        if effective_month is None:
            raise DomainError("Choose the month from which the new fee applies.")
        first = date(effective_month.year, effective_month.month, 1)
        if first < date(today.year, today.month, 1):
            raise DomainError("The month from which the fee changes cannot be in the past.")
        updated = _change_pending(membership, series, new_fee, new_currency, new_due_day, first)

    created = _create_missing(
        membership, client, series, new_fee, new_currency, category, new_starts_on, new_due_day, today)
    if changed or created:
        record_event(
            organization=membership.organization,
            actor=membership.user,
            action=FEE_CHANGED,
            entity=series,
            metadata={
                "client": str(client.pk),
                "effective_month": effective_month.isoformat()[:7] if effective_month else None,
                "updated": updated,
                "created": created,
            },
        )
    return updated + created


def future_fee_entries(membership, client):
    """The pending fee entries of the client due after today (FIN-018)."""
    today = company_today(membership.organization)
    return FinanceEntry.objects.filter(
        organization=membership.organization,
        client=client,
        series__kind=SeriesKind.CLIENT_FEE.value,
        status=EntryStatus.PENDING.value,
        due_date__gt=today,
        invoice__isnull=True,
    )


@transaction.atomic
def decide_future_fee_entries(membership, client, decision):
    """Apply the owner's choice when a client is set inactive. Paid entries are never removed (FIN-018)."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    future = future_fee_entries(membership, client)
    if decision not in (KEEP_FUTURE_FEE_ENTRIES, REMOVE_FUTURE_FEE_ENTRIES):
        raise DomainError("Choose whether to remove the client's future fee entries.")
    if decision == REMOVE_FUTURE_FEE_ENTRIES:
        removed = 0
        future.update(fee_month=None)  # these months are free again, in case the client comes back
        for entry in future:
            entry.delete()  # soft delete (DAT-007)
            removed += 1
        record_event(
            organization=membership.organization,
            actor=membership.user,
            action=FEE_ENTRIES_REMOVED,
            entity=client,
            metadata={"removed": removed},
        )
    return decision
