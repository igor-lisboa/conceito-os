"""Finance entries: create, edit, status, delete, the month list and its totals (DLV-071; FIN-010 to FIN-013,
FIN-023, FIN-024, FIN-028; D-68, D-69).

Owner only (FIN-007): every rule checks MANAGE_FINANCE first. Overdue is computed from the company's date
(FIN-013, G-17). Realized = paid entries; Forecast = paid plus pending, overdue included (FIN-023).
Every create, edit, status change and delete is audited (FIN-028). The audit carries ids and changed field names,
never the description or the notes.
"""

import calendar
from datetime import date, datetime, time
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum

from apps.accounts.permissions import Capability, require_capability
from apps.clients.queries import visible_clients
from apps.core.audit import record_event
from apps.core.currency import Currency
from apps.core.exceptions import DomainError, NotFound
from apps.core.timezones import company_today, company_zone

from .models import CategoryType, EntryStatus, FinanceEntry
from .services import category_for_entry

ENTRY_CREATED = "finance.entry_created"
ENTRY_UPDATED = "finance.entry_updated"
ENTRY_STATUS_CHANGED = "finance.entry_status_changed"
ENTRY_DELETED = "finance.entry_deleted"

DESCRIPTION_MAX_LENGTH = 200
NOTES_MAX_LENGTH = 1000
STATUS_FILTERS = ("all", "pending", "paid", "overdue")


def scoped_entry(membership, entry_pk):
    entry = FinanceEntry.objects.select_related("category", "client").filter(
        organization=membership.organization, pk=entry_pk
    ).first()
    if entry is None:
        raise NotFound("Entry not found.")
    return entry


def month_bounds(year, month):
    last = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last)


def is_overdue(entry, today):
    """Computed, never stored (FIN-013): pending and due before today."""
    return entry.status == EntryStatus.PENDING.value and entry.due_date < today


def _paid_at(organization, status, paid_on):
    if status != EntryStatus.PAID.value:
        return None
    day = paid_on or company_today(organization)
    return datetime.combine(day, time(12, 0), tzinfo=company_zone(organization))


def _paid_date_for_update(organization, status, paid_on, was_paid, current_paid_at):
    """A paid entry keeps its paid date unless one is typed (FIN-012); a newly paid entry gets today."""
    if status != EntryStatus.PAID.value:
        return None
    if paid_on or not was_paid:
        return _paid_at(organization, status, paid_on)
    return current_paid_at


def _clean_description(description):
    description = (description or "").strip()
    if not description:
        raise DomainError("Enter a description.")
    if len(description) > DESCRIPTION_MAX_LENGTH:
        raise DomainError("The description is too long.")
    return description


def _clean_notes(notes):
    notes = (notes or "").strip()
    if len(notes) > NOTES_MAX_LENGTH:
        raise DomainError("The notes are too long.")
    return notes


def _check_status(status):
    if status not in EntryStatus.values():
        raise DomainError("Unknown status.")


def _client_for(membership, client_pk):
    if client_pk is None:
        return None
    client = visible_clients(membership, include_archived=True).filter(pk=client_pk).first()
    if client is None:
        raise DomainError("Choose a client of this agency.")
    return client


@transaction.atomic
def create_entry(membership, *, description, entry_type, category_pk, amount, due_date, client_pk=None,
                 notes="", status=EntryStatus.PENDING.value, paid_on=None, series=None,
                 currency=Currency.BRL.value, fee_month=None):
    require_capability(membership, Capability.MANAGE_FINANCE)
    description = _clean_description(description)
    _check_currency(currency)
    notes = _clean_notes(notes)
    _check_status(status)
    if due_date is None:
        raise DomainError("Enter the due date.")
    if amount is None or amount <= 0:
        raise DomainError("The amount must be above zero.")
    category = category_for_entry(membership, category_pk, entry_type)
    client = _client_for(membership, client_pk)

    entry = FinanceEntry.objects.create(
        organization=membership.organization,
        description=description,
        type=entry_type,
        category=category,
        amount=amount,
        currency=currency,
        due_date=due_date,
        status=status,
        paid_at=_paid_at(membership.organization, status, paid_on),
        client=client,
        notes=notes,
        series=series,
        fee_month=fee_month,
    )
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=ENTRY_CREATED,
        entity=entry,
        metadata={"type": entry_type, "status": status, "due_date": due_date.isoformat()},
    )
    return entry


@transaction.atomic
def update_entry(membership, entry, *, description, entry_type, category_pk, amount, due_date, client_pk=None,
                 notes="", status=EntryStatus.PENDING.value, paid_on=None, currency=Currency.BRL.value):
    require_capability(membership, Capability.MANAGE_FINANCE)
    entry = scoped_entry(membership, entry.pk)
    description = _clean_description(description)
    notes = _clean_notes(notes)
    _check_status(status)
    if amount is None or amount <= 0:
        raise DomainError("The amount must be above zero.")
    was_paid = entry.status == EntryStatus.PAID.value

    # An archived category stays on old entries (FIN-019): it is only checked when the person picks another one.
    if str(category_pk) == str(entry.category_id):
        category = entry.category
        if category.type != entry_type:
            raise DomainError("The category does not match the type of the entry.")
    else:
        category = category_for_entry(membership, category_pk, entry_type)
    client = _client_for(membership, client_pk)

    before = {
        "description": entry.description,
        "type": entry.type,
        "category": entry.category_id,
        "amount": entry.amount,
        "due_date": entry.due_date,
        "status": entry.status,
        "client": entry.client_id,
        "notes": entry.notes,
    }
    if (entry.amount, entry.currency, entry.due_date) != (amount, currency, due_date):
        entry.edited_by_hand = True  # a later change of the client's fee leaves this entry as it is (FIN-017)
    entry.description = description
    entry.type = entry_type
    entry.category = category
    _check_currency(currency)
    entry.amount = amount
    entry.currency = currency
    entry.due_date = due_date
    entry.status = status
    entry.paid_at = _paid_date_for_update(membership.organization, status, paid_on, was_paid, entry.paid_at)
    entry.client = client
    entry.notes = notes
    entry.save()

    after = {
        "description": entry.description,
        "type": entry.type,
        "category": entry.category_id,
        "amount": entry.amount,
        "due_date": entry.due_date,
        "status": entry.status,
        "client": entry.client_id,
        "notes": entry.notes,
    }
    changed = sorted(key for key in before if before[key] != after[key])
    if changed:
        record_event(
            organization=membership.organization,
            actor=membership.user,
            action=ENTRY_UPDATED,
            entity=entry,
            metadata={"changed": changed},
        )
    return entry


@transaction.atomic
def set_status(membership, entry_pk, status, paid_on=None):
    """Mark an entry paid or pending, in the row (FIN-012). Setting it back to pending clears the paid date."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    entry = scoped_entry(membership, entry_pk)
    _check_status(status)
    if entry.status == status:
        return entry
    previous = entry.status
    entry.status = status
    entry.paid_at = _paid_at(membership.organization, status, paid_on)
    entry.save(update_fields=["status", "paid_at", "updated_at"])
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=ENTRY_STATUS_CHANGED,
        entity=entry,
        metadata={"from": previous, "to": status},
    )
    return entry


@transaction.atomic
def delete_entry(membership, entry_pk):
    require_capability(membership, Capability.MANAGE_FINANCE)
    entry = scoped_entry(membership, entry_pk)
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=ENTRY_DELETED,
        entity=entry,
        metadata={"type": entry.type, "status": entry.status},
    )
    entry.delete()  # soft delete (DAT-007)
    return entry


def month_entries(membership, first, last, status_filter="all"):
    """The entries due in the month, filtered by status. Overdue is pending and due before today (FIN-013)."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    if status_filter not in STATUS_FILTERS:
        status_filter = "all"
    today = company_today(membership.organization)
    query = FinanceEntry.objects.select_related("category", "client").filter(
        organization=membership.organization, due_date__range=(first, last)
    )
    if status_filter == "pending":
        query = query.filter(status=EntryStatus.PENDING.value)
    elif status_filter == "paid":
        query = query.filter(status=EntryStatus.PAID.value)
    elif status_filter == "overdue":
        query = query.filter(status=EntryStatus.PENDING.value, due_date__lt=today)
    entries = list(query)
    for entry in entries:
        entry.overdue = is_overdue(entry, today)
    return entries


def _check_currency(currency):
    if currency not in {code.value for code in Currency}:
        raise DomainError("Unknown currency.")


def month_totals(membership, first, last, currency=Currency.BRL.value):
    """Realized (paid) and Forecast (paid plus pending) by type for the month (FIN-023, D-69).

    One currency at a time (D-130): reais by default. Other currencies are never added to reais.
    """
    require_capability(membership, Capability.MANAGE_FINANCE)
    base = FinanceEntry.objects.filter(
        organization=membership.organization, due_date__range=(first, last), currency=currency,
    )
    totals = {}
    for label, scope in (
        ("realized", base.filter(status=EntryStatus.PAID.value)),
        ("forecast", base),
    ):
        totals[label] = {}
        for category_type in CategoryType:
            total = scope.filter(type=category_type.value).aggregate(total=Sum("amount"))["total"]
            totals[label][category_type.value] = total or Decimal("0.00")
    return totals


def totals_by_currency(membership, first, last):
    """The month's totals for every currency that has an entry in it (UXC-24, D-130). Each one stands alone."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    codes = (
        FinanceEntry.objects.filter(organization=membership.organization, due_date__range=(first, last))
        .values_list("currency", flat=True)
        .distinct()
    )
    return {code: month_totals(membership, first, last, currency=code) for code in sorted(set(codes))}
