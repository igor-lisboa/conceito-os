"""Tax invoices the agency issued to its clients (DLV-206; D-11, FIN-031, D-202). Owner only (FIN-007).

The invoice is issued in the city's or the accountant's system; here the owner records it and says which income
entries it covers. Its amount is the sum of those entries, so the two can never disagree: while an entry is on an
invoice, its amount, currency, client and type do not change.
"""

from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import transaction
from django.utils import timezone

from apps.accounts.permissions import Capability, require_capability
from apps.clients.queries import pick, visible_clients
from apps.core.audit import record_event
from apps.core.exceptions import DomainError, NotFound
from apps.core.timezones import company_today

from .models import AgencyInvoice, CategoryType, EntryStatus, FinanceEntry

OPEN, PAID, OVERDUE, CANCELED = "open", "paid", "overdue", "canceled"


def invoices(membership):
    """Every invoice, newest first, each with its computed `state`."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    today = company_today(membership.organization)
    rows = list(
        AgencyInvoice.objects.filter(organization=membership.organization)
        .select_related("client").prefetch_related("entries")
    )
    for invoice in rows:
        invoice.state = _state(invoice, today)
    return rows


def _state(invoice, today):
    if invoice.canceled_at is not None:
        return CANCELED
    pending = [entry for entry in invoice.entries.all() if entry.status == EntryStatus.PENDING.value]
    if not pending:
        return PAID
    return OVERDUE if any(entry.due_date < today for entry in pending) else OPEN


def client_for_invoice(membership, client_pk):
    require_capability(membership, Capability.MANAGE_FINANCE)
    client = pick(visible_clients(membership, include_archived=True), client_pk)
    if client is None:
        raise NotFound("Client not found.")
    return client


def entries_to_invoice(membership, client):
    """The client's income with no invoice yet, up to the end of the current month and the next one."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    today = company_today(membership.organization)
    after_next = today.replace(day=1)
    for _month in range(2):
        after_next = (after_next.replace(day=28) + timedelta(days=4)).replace(day=1)
    return FinanceEntry.objects.filter(
        organization=membership.organization, client=client, type=CategoryType.INCOME.value, invoice__isnull=True,
        due_date__lt=after_next,
    ).order_by("due_date", "id")


@transaction.atomic
def issue(membership, client, *, number, issued_on, entry_pks, url=""):
    require_capability(membership, Capability.MANAGE_FINANCE)
    number, url = (number or "").strip(), (url or "").strip()
    if not number:
        raise DomainError("Enter the number of the invoice.")
    if len(number) > 40:
        raise DomainError("The number is too long.")
    if issued_on is None or issued_on > company_today(membership.organization):
        raise DomainError("Enter the date of the invoice, up to today.")
    if url:
        try:
            URLValidator(schemes=["http", "https"])(url)
        except ValidationError:
            raise DomainError("Enter a valid web address for the invoice.") from None
    same_number = AgencyInvoice.objects.filter(
        organization=membership.organization, number=number, canceled_at__isnull=True)
    if same_number.exists():
        raise DomainError("There is already an invoice with this number.")
    wanted = {str(pk) for pk in entry_pks}
    covered = [
        entry for entry in entries_to_invoice(membership, client).select_for_update() if str(entry.pk) in wanted]
    if not covered:
        raise DomainError("Choose at least one entry.")
    if len(covered) != len(wanted):
        raise DomainError("One of the entries can no longer be invoiced. Choose again.")
    if len({entry.currency for entry in covered}) > 1:
        raise DomainError("An invoice has one currency. Choose entries of the same currency.")
    invoice = AgencyInvoice.objects.create(
        organization=membership.organization, client=client, number=number, issued_on=issued_on, url=url[:500],
        amount=sum(entry.amount for entry in covered), currency=covered[0].currency,
    )
    FinanceEntry.objects.filter(pk__in=[entry.pk for entry in covered]).update(invoice=invoice)
    record_event(
        organization=membership.organization, actor=membership.user, action="finance.invoice_recorded",
        entity=invoice, metadata={"client": str(client.pk), "entries": len(covered)},
    )
    return invoice


@transaction.atomic
def cancel(membership, invoice_pk):
    """The record stays, marked as canceled, and its entries can go on another invoice."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    invoice = AgencyInvoice.objects.select_for_update().filter(
        organization=membership.organization, pk=invoice_pk).first()
    if invoice is None:
        raise NotFound("Invoice not found.")
    if invoice.canceled_at is not None:
        raise DomainError("This invoice is already canceled.")
    invoice.canceled_at = timezone.now()
    invoice.save(update_fields=["canceled_at"])
    invoice.entries.update(invoice=None)
    record_event(
        organization=membership.organization, actor=membership.user, action="finance.invoice_canceled",
        entity=invoice, metadata={},
    )
    return invoice


def refuse_when_invoiced(entry, **new_values):
    """Stop a change that would make an entry differ from the invoice it is on. With no values: a deletion."""
    if entry.invoice_id is None:
        return
    if not new_values or any(getattr(entry, name) != value for name, value in new_values.items()):
        raise DomainError("This entry is on invoice {number}. Cancel the invoice first.", number=entry.invoice.number)
