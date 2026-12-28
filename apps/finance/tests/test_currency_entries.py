"""Each finance amount keeps its own currency (UXC-24, D-130). Reais figures never include other currencies.

Other currencies are totalled on their own: they are shown per currency, never added to reais or to each other.
"""

from datetime import timedelta
from decimal import Decimal

from django.urls import reverse

from apps.core.currency import Currency
from apps.core.exceptions import DomainError
from apps.finance import cashflow, entries
from apps.finance.models import CategoryType, FinanceEntry

from .test_entries import EntryBase


class EntryCurrencyTests(EntryBase):
    def month_of_today(self):
        return entries.month_bounds(self.today.year, self.today.month)

    def test_an_entry_keeps_the_currency_it_was_typed_in(self):
        entry = self.new(currency=Currency.USD.value, amount=Decimal("200.00"), due_date=self.today)

        self.assertEqual(FinanceEntry.objects.get(pk=entry.pk).currency, "USD")

    def test_reais_is_the_default_currency(self):
        entry = self.new()

        self.assertEqual(entry.currency, Currency.BRL.value)

    def test_an_unknown_currency_is_refused(self):
        with self.assertRaisesMessage(DomainError, "Unknown currency."):
            self.new(currency="XYZ")

    def test_the_reais_totals_leave_other_currencies_out(self):
        first, last = self.month_of_today()
        self.new(amount=Decimal("1500.00"), due_date=self.today)
        self.new(currency=Currency.USD.value, amount=Decimal("200.00"), due_date=self.today)

        totals = entries.month_totals(self.owner, first, last)

        self.assertEqual(totals["forecast"][CategoryType.INCOME.value], Decimal("1500.00"))

    def test_each_currency_is_totalled_on_its_own(self):
        first, last = self.month_of_today()
        self.new(amount=Decimal("1500.00"), due_date=self.today)
        self.new(currency=Currency.USD.value, amount=Decimal("200.00"), due_date=self.today)

        by_currency = entries.totals_by_currency(self.owner, first, last)

        self.assertEqual(set(by_currency), {"BRL", "USD"})
        self.assertEqual(by_currency["USD"]["forecast"][CategoryType.INCOME.value], Decimal("200.00"))
        self.assertEqual(by_currency["BRL"]["forecast"][CategoryType.INCOME.value], Decimal("1500.00"))

    def test_the_cash_flow_categories_are_in_reais_only(self):
        today = self.today
        self.new(amount=Decimal("1500.00"), due_date=self.today)
        self.new(currency=Currency.USD.value, amount=Decimal("200.00"), due_date=self.today)

        rows = cashflow.category_totals(self.owner, today.year, today.month)
        caixa = [row for row in rows if row["name"] == "Caixa"]

        self.assertEqual(sum(row["forecast"] for row in caixa), Decimal("1500.00"))

    def test_the_entries_page_shows_other_currencies_with_their_own_symbol(self):
        self.new(currency=Currency.USD.value, amount=Decimal("200.00"), due_date=self.today)
        month = f"{self.today.year:04d}-{self.today.month:02d}"
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("finance_entries"), {"month": month})

        self.assertContains(response, "US$")
        self.assertContains(response, "US dollar")
        self.assertContains(response, "Each currency stands alone: nothing is converted.")

    def test_the_entry_form_saves_the_chosen_currency(self):
        self.agency.currencies = ["BRL", "EUR"]  # Igor, 2026-12-28: entries use the company's currencies
        self.agency.save(update_fields=["currencies"])
        self.client.force_login(self.owner.user)
        response = self.client.post(reverse("finance_entry_create"), {
            "description": "Licença de software",
            "entry_type": CategoryType.EXPENSE.value,
            "category": self.expense.pk,
            "amount": "99,90",
            "currency": Currency.EUR.value,
            "due_date": (self.today + timedelta(days=3)).isoformat(),
            "status": "pending",
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(FinanceEntry.objects.get(description="Licença de software").currency, "EUR")

    def test_the_entry_form_without_a_currency_saves_reais(self):
        self.client.force_login(self.owner.user)
        self.client.post(reverse("finance_entry_create"), {
            "description": "Conta de luz",
            "entry_type": CategoryType.EXPENSE.value,
            "category": self.expense.pk,
            "amount": "150,00",
            "due_date": (self.today + timedelta(days=3)).isoformat(),
            "status": "pending",
        })

        self.assertEqual(FinanceEntry.objects.get(description="Conta de luz").currency, "BRL")
