"""Tax invoices the agency issued (DLV-206; D-11, FIN-031, D-202)."""

from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.clients.models import Client
from apps.core.exceptions import DomainError, Forbidden, NotFound
from apps.core.testing import make_membership, make_organization, make_owner
from apps.core.timezones import company_today
from apps.finance import client_fee, entries, invoices, recurring
from apps.finance.models import AgencyInvoice, CategoryType, FinanceCategory, FinanceEntry
from apps.finance.services import ensure_default_categories


class InvoiceBase(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.today = company_today(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        ensure_default_categories(self.owner)
        self.income = FinanceCategory.objects.filter(organization=self.agency, type="income").first()

    def entry(self, amount="100.00", days=0, client=None, **fields):
        return entries.create_entry(
            self.owner, description="Fotos", entry_type=CategoryType.INCOME.value, category_pk=self.income.pk,
            amount=Decimal(amount), due_date=self.today + timedelta(days=days),
            client_pk=(client or self.bakery).pk, **fields)

    def issue(self, *covered, number="NF 1", **fields):
        return invoices.issue(self.owner, self.bakery, number=number, issued_on=self.today,
                              entry_pks=[entry.pk for entry in covered], **fields)

    def state(self, invoice):
        return next(row.state for row in invoices.invoices(self.owner) if row.pk == invoice.pk)


class InvoiceRulesTests(InvoiceBase):
    def test_the_amount_is_the_sum_of_the_entries_and_the_state_follows_them(self):
        first, second = self.entry("100.10"), self.entry("50.05", days=-2)

        invoice = self.issue(first, second)

        self.assertEqual(invoice.amount, Decimal("150.15"))
        self.assertEqual(self.state(invoice), "overdue")
        entries.set_status(self.owner, second.pk, "paid")
        self.assertEqual(self.state(invoice), "open")
        entries.set_status(self.owner, first.pk, "paid")
        self.assertEqual(self.state(invoice), "paid")

    def test_an_entry_is_on_one_invoice_at_a_time(self):
        entry = self.entry()
        self.issue(entry)

        with self.assertRaisesMessage(DomainError, "Choose at least one"):
            self.issue(entry, number="NF 2")

    def test_only_income_of_this_client_in_one_currency(self):
        other = Client.objects.create(organization=self.agency, name="Clínica")
        with self.assertRaisesMessage(DomainError, "can no longer be invoiced"):
            self.issue(self.entry(), self.entry(client=other))
        with self.assertRaisesMessage(DomainError, "one currency"):
            self.issue(self.entry(), self.entry(currency="USD"))
        self.assertFalse(AgencyInvoice.objects.exists())

    def test_the_number_is_used_once_until_the_invoice_is_canceled(self):
        first = self.issue(self.entry())
        with self.assertRaisesMessage(DomainError, "already an invoice"):
            self.issue(self.entry())

        invoices.cancel(self.owner, first.pk)

        self.assertEqual(self.issue(self.entry()).number, "NF 1")

    def test_a_canceled_invoice_stays_and_frees_its_entries(self):
        entry = self.entry()
        invoice = self.issue(entry)

        invoices.cancel(self.owner, invoice.pk)

        self.assertEqual(self.state(invoice), "canceled")
        self.assertIn(entry, invoices.entries_to_invoice(self.owner, self.bakery))
        with self.assertRaisesMessage(DomainError, "already canceled"):
            invoices.cancel(self.owner, invoice.pk)

    def test_an_invoiced_entry_keeps_its_amount_and_is_not_deleted_but_can_be_paid(self):
        entry = self.entry()
        self.issue(entry)
        values = {"description": "Fotos", "entry_type": "income", "category_pk": self.income.pk,
                  "due_date": self.today, "client_pk": self.bakery.pk}

        with self.assertRaisesMessage(DomainError, "NF 1"):
            entries.update_entry(self.owner, entry, amount=Decimal("99"), **values)
        with self.assertRaisesMessage(DomainError, "NF 1"):
            entries.delete_entry(self.owner, entry.pk)

        entries.update_entry(self.owner, entry, amount=Decimal("100.00"), status="paid", **values)
        self.assertEqual(FinanceEntry.objects.get(pk=entry.pk).status, "paid")

    def test_a_fee_change_a_stop_and_an_inactive_client_leave_invoiced_entries_alone(self):
        start = self.today.replace(day=1)
        fee = {"new_starts_on": start, "new_due_day": 28, "old_due_day": 28}
        client_fee.apply_client_fee(
            self.owner, self.bakery, old_fee=None, new_fee=Decimal("500"), effective_month=None, **fee)
        months = list(FinanceEntry.objects.filter(client=self.bakery).order_by("due_date"))
        self.issue(months[1])

        client_fee.apply_client_fee(self.owner, self.bakery, old_fee=Decimal("500"), new_fee=Decimal("700"),
                                    effective_month=self.today, **fee)
        recurring.stop_repeating(self.owner, months[0].pk)

        kept = FinanceEntry.objects.get(pk=months[1].pk)
        self.assertEqual(kept.amount, Decimal("500"))
        self.assertNotIn(kept, client_fee.future_fee_entries(self.owner, self.bakery))


class InvoiceAccessTests(InvoiceBase):
    # FIN-007
    def test_only_the_owner_and_only_the_own_company(self):
        invoice = self.issue(self.entry())
        manager = make_membership(self.agency, "account_manager", username="gerente")
        with self.assertRaises(Forbidden):
            invoices.invoices(manager)
        other = make_membership(make_organization("Outra"), "owner", username="outra")
        self.assertEqual(invoices.invoices(other), [])
        with self.assertRaises(NotFound):
            invoices.cancel(other, invoice.pk)
        with self.assertRaises(NotFound):
            invoices.client_for_invoice(other, self.bakery.pk)

    def test_the_page_records_an_invoice_and_keeps_what_was_typed_when_refused(self):
        entry = self.entry()
        self.client.force_login(self.owner.user)
        url = f"{reverse('finance_invoice_create')}?client={self.bakery.pk}"
        self.assertContains(self.client.get(url), "Fotos")
        data = {"client": self.bakery.pk, "number": "NF 9", "issued_on": self.today.isoformat(), "entry": [entry.pk]}

        refused = self.client.post(url, {**data, "url": "javascript:alert(1)"})
        self.assertContains(refused, "NF 9")
        self.assertFalse(AgencyInvoice.objects.exists())

        self.assertContains(self.client.post(url, data, follow=True), "NF 9")
