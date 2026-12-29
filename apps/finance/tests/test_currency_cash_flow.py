"""Opening balances, carries and cash flow per currency, with no conversion (D-158 answer 2, D-130; FIN-020, FIN-027).

Hand-calculated: every figure is in the currency of its own line.
"""

from datetime import date
from decimal import Decimal

from django.urls import reverse

from apps.core.models import AuditEvent
from apps.finance import annual, cashflow
from apps.finance.models import EntryStatus, MonthOpeningBalance

from .test_cash_flow import CashFlowBase

JAN = date(2027, 1, 10)
FEB = date(2027, 2, 10)


class CurrencyCashFlowTests(CashFlowBase):
    def test_each_currency_has_its_own_opening_balance_and_no_conversion(self):
        cashflow.set_opening_balance(self.owner, 2027, 1, Decimal("1000"))
        cashflow.set_opening_balance(self.owner, 2027, 1, Decimal("500"), currency="USD")

        self.assertEqual(cashflow.opening_balance(self.owner, 2027, 1), ("typed", Decimal("1000")))
        self.assertEqual(cashflow.opening_balance(self.owner, 2027, 1, currency="USD"), ("typed", Decimal("500")))

    def test_the_carry_of_a_currency_uses_only_its_own_realized_profit(self):
        cashflow.set_opening_balance(self.owner, 2027, 1, Decimal("1000"))
        cashflow.set_opening_balance(self.owner, 2027, 1, Decimal("500"), currency="USD")
        self.paid(JAN, "999", entry_type="income")  # reais, paid
        self.new(
            due_date=JAN, amount=Decimal("200"), entry_type="income", category_pk=self.income.pk,
            status=EntryStatus.PAID.value, paid_on=JAN, currency="USD",
        )

        self.assertEqual(cashflow.opening_balance(self.owner, 2027, 2), ("carried", Decimal("1999.00")))
        self.assertEqual(cashflow.opening_balance(self.owner, 2027, 2, currency="USD"), ("carried", Decimal("700.00")))

    def test_a_currency_with_no_typed_balance_is_nd_even_when_reais_has_one(self):
        cashflow.set_opening_balance(self.owner, 2027, 1, Decimal("1000"))
        self.new(
            due_date=FEB, amount=Decimal("80"), entry_type="income", category_pk=self.income.pk,
            status=EntryStatus.PAID.value, paid_on=FEB, currency="EUR",
        )

        self.assertEqual(cashflow.opening_balance(self.owner, 2027, 2, currency="EUR"), (None, None))
        self.assertIsNone(cashflow.month_cash_flow(self.owner, 2027, 2, currency="EUR")["opening"])

    def test_the_categories_of_a_currency_hold_only_its_entries(self):
        self.new(
            due_date=JAN, amount=Decimal("300"), entry_type="expense", category_pk=self.expense.pk,
            currency="USD",
        )
        self.paid(JAN, "10", entry_type="expense")

        usd = cashflow.category_totals(self.owner, 2027, 1, currency="USD")
        reais = cashflow.category_totals(self.owner, 2027, 1)

        self.assertEqual([item["forecast"] for item in usd], [Decimal("300.00")])
        self.assertEqual([item["forecast"] for item in reais], [Decimal("10.00")])

    def test_reais_is_listed_first_then_every_other_currency_in_use(self):
        self.new(due_date=JAN, amount=Decimal("1"), entry_type="income", category_pk=self.income.pk, currency="GBP")
        cashflow.set_opening_balance(self.owner, 2027, 1, Decimal("5"), currency="USD")

        self.assertEqual(cashflow.currencies_in_use(self.owner), ["BRL", "GBP", "USD"])

    def test_the_currencies_of_the_company_show_before_their_first_entry(self):
        """FIN-025, D-195: a chosen currency can get its opening balance on day one; an old one is never hidden."""
        self.owner.organization.currencies = ["USD", "BRL"]
        self.owner.organization.save(update_fields=["currencies"])
        self.new(due_date=JAN, amount=Decimal("1"), entry_type="income", category_pk=self.income.pk, currency="GBP")

        self.assertEqual(cashflow.currencies_in_use(self.owner), ["USD", "BRL", "GBP"])

    def test_the_annual_rows_follow_the_currency(self):
        cashflow.set_opening_balance(self.owner, 2027, 1, Decimal("500"), currency="USD")
        self.new(
            due_date=JAN, amount=Decimal("100"), entry_type="income", category_pk=self.income.pk,
            status=EntryStatus.PAID.value, paid_on=JAN, currency="USD",
        )

        rows = annual.year_rows(self.owner, 2027, currency="USD")

        self.assertEqual(rows[0]["realized"]["closing"], Decimal("600.00"))
        self.assertEqual(rows[1]["realized"]["opening"], Decimal("600.00"))

    def test_the_audit_event_names_the_currency(self):
        cashflow.set_opening_balance(self.owner, 2027, 1, Decimal("50"), currency="USD")

        event = AuditEvent.objects.get(action="finance.opening_balance_set")
        self.assertEqual(event.metadata["currency"], "USD")


class CurrencyCashFlowViewTests(CashFlowBase):
    def test_the_page_has_a_section_per_currency_in_use(self):
        self.client.force_login(self.owner.user)
        self.new(due_date=JAN, amount=Decimal("100"), entry_type="income", category_pk=self.income.pk,
                 currency="USD")

        response = self.client.get(reverse("finance_cash_flow"), {"month": "2027-01"})

        self.assertContains(response, 'id="opening-amount-USD"')
        self.assertContains(response, 'name="currency" value="USD"')
        self.assertContains(response, "nothing is converted")

    def test_every_finance_tab_shows_a_chosen_currency_with_no_money_yet(self):
        """FIN-020, FIN-024 to FIN-026, D-195."""
        self.client.force_login(self.owner.user)
        self.owner.organization.currencies = ["BRL", "USD"]
        self.owner.organization.save(update_fields=["currencies"])

        self.assertContains(self.client.get(reverse("finance_cash_flow")), 'id="opening-amount-USD"')
        self.assertContains(self.client.get(reverse("finance_annual")), "US$ 0,00")
        self.assertContains(self.client.get(reverse("finance_entries")), "US$ 0,00")

    def test_posting_a_balance_in_a_currency_saves_that_currency(self):
        self.client.force_login(self.owner.user)

        response = self.client.post(
            reverse("finance_opening_balance"), {"month": "2027-01", "amount": "250,00", "currency": "USD"}
        )

        self.assertRedirects(response, reverse("finance_cash_flow") + "?month=2027-01")
        self.assertEqual(cashflow.opening_balance(self.owner, 2027, 1, currency="USD"), ("typed", Decimal("250.00")))
        self.assertEqual(cashflow.opening_balance(self.owner, 2027, 1), (None, None))

    def test_an_unknown_currency_is_refused_on_the_balance(self):
        self.client.force_login(self.owner.user)

        self.client.post(reverse("finance_opening_balance"), {"month": "2027-01", "amount": "5", "currency": "XXX"})

        self.assertFalse(MonthOpeningBalance.objects.filter(currency="XXX").exists())
