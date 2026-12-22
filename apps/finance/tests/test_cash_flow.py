"""Cash flow and opening balances (DLV-074; FIN-020 to FIN-025, FIN-021 audit, FIN-022 N/D).

The figures are hand-calculated from the entries of each test. Every amount is in reais.
"""

from datetime import date
from decimal import Decimal

from django.urls import reverse

from apps.core.exceptions import DomainError, Forbidden
from apps.core.models import AuditEvent
from apps.finance import cashflow
from apps.finance.models import EntryStatus, FinanceEntry
from apps.finance.money import parse_amount, parse_balance

from .test_entries import EntryBase

JAN = date(2027, 1, 10)
FEB = date(2027, 2, 10)
MAR = date(2027, 3, 10)


class CashFlowBase(EntryBase):
    def setUp(self):
        super().setUp()
        self.income_cat = self.income
        self.expense_cat = self.expense

    def paid(self, due, amount, entry_type="income"):
        category = self.income_cat if entry_type == "income" else self.expense_cat
        return self.new(
            due_date=due,
            amount=Decimal(amount),
            entry_type=entry_type,
            category_pk=category.pk,
            status=EntryStatus.PAID.value,
            paid_on=due,
        )

    def pending(self, due, amount, entry_type="income"):
        category = self.income_cat if entry_type == "income" else self.expense_cat
        return self.new(due_date=due, amount=Decimal(amount), entry_type=entry_type, category_pk=category.pk)


class MoneyTests(CashFlowBase):
    def test_a_balance_may_be_negative_or_zero_an_amount_may_not(self):
        self.assertEqual(parse_balance("-1.200,50"), Decimal("-1200.50"))
        self.assertEqual(parse_balance("0"), Decimal("0"))
        self.assertEqual(parse_balance("1500,00"), Decimal("1500.00"))
        with self.assertRaisesMessage(DomainError, "The amount must be above zero."):
            parse_amount("0")


class OpeningBalanceRuleTests(CashFlowBase):
    def test_a_month_with_nothing_to_carry_is_nd_and_its_closing_too(self):
        self.assertEqual(cashflow.opening_balance(self.owner, 2027, 1), (None, None))

        flow = cashflow.month_cash_flow(self.owner, 2027, 1)

        self.assertIsNone(flow["opening"])
        self.assertIsNone(flow["rows"]["realized"]["closing"])
        self.assertIsNone(flow["rows"]["forecast"]["closing"])

    def test_a_typed_balance_is_the_opening_of_its_month(self):
        cashflow.set_opening_balance(self.owner, 2027, 1, Decimal("1000.00"))

        self.assertEqual(cashflow.opening_balance(self.owner, 2027, 1), ("typed", Decimal("1000.00")))

    def test_realized_closing_carries_to_the_next_month_and_pending_money_does_not(self):
        # January: paid income 500, paid expense 200, pending income 300
        cashflow.set_opening_balance(self.owner, 2027, 1, Decimal("1000.00"))
        self.paid(JAN, "500.00")
        self.paid(JAN, "200.00", entry_type="expense")
        self.pending(JAN, "300.00")

        jan = cashflow.month_cash_flow(self.owner, 2027, 1)
        self.assertEqual(jan["rows"]["realized"]["profit"], Decimal("300.00"))
        self.assertEqual(jan["rows"]["realized"]["closing"], Decimal("1300.00"))
        self.assertEqual(jan["rows"]["forecast"]["income"], Decimal("800.00"))
        self.assertEqual(jan["rows"]["forecast"]["profit"], Decimal("600.00"))
        self.assertEqual(jan["rows"]["forecast"]["closing"], Decimal("1600.00"))

        # February carries the realized closing of January (1300), not the forecast (1600)
        self.assertEqual(cashflow.opening_balance(self.owner, 2027, 2), ("carried", Decimal("1300.00")))
        self.paid(FEB, "100.00")
        self.assertEqual(cashflow.opening_balance(self.owner, 2027, 3), ("carried", Decimal("1400.00")))

    def test_a_typed_balance_overrides_its_month_and_later_months_chain_from_it(self):
        cashflow.set_opening_balance(self.owner, 2027, 1, Decimal("1000.00"))
        self.paid(JAN, "500.00")
        self.paid(FEB, "100.00")

        cashflow.set_opening_balance(self.owner, 2027, 2, Decimal("5000.00"))

        self.assertEqual(cashflow.opening_balance(self.owner, 2027, 2), ("typed", Decimal("5000.00")))
        self.assertEqual(cashflow.opening_balance(self.owner, 2027, 3), ("carried", Decimal("5100.00")))

    def test_a_negative_opening_balance_carries_its_sign(self):
        cashflow.set_opening_balance(self.owner, 2027, 1, parse_balance("-200,00"))
        self.paid(JAN, "50.00")

        self.assertEqual(cashflow.opening_balance(self.owner, 2027, 2), ("carried", Decimal("-150.00")))

    def test_a_month_before_the_first_typed_balance_is_nd(self):
        cashflow.set_opening_balance(self.owner, 2027, 3, Decimal("1000.00"))

        self.assertEqual(cashflow.opening_balance(self.owner, 2027, 2), (None, None))

    def test_a_typed_balance_is_audited_with_its_old_and_new_amount(self):
        cashflow.set_opening_balance(self.owner, 2027, 1, Decimal("1000.00"))
        cashflow.set_opening_balance(self.owner, 2027, 1, Decimal("1200.00"))

        events = list(AuditEvent.objects.filter(action=cashflow.OPENING_BALANCE_SET).order_by("created_at"))
        self.assertEqual(len(events), 2)
        self.assertEqual(events[1].metadata["from"], "1000.00")
        self.assertEqual(events[1].metadata["to"], "1200.00")
        self.assertEqual(events[1].metadata["month"], "2027-01")

    def test_an_empty_balance_is_refused(self):
        with self.assertRaisesMessage(DomainError, "Enter the opening balance."):
            cashflow.set_opening_balance(self.owner, 2027, 1, None)


class CategoryTotalsTests(CashFlowBase):
    def test_totals_by_category_are_realized_and_forecast(self):
        self.paid(JAN, "500.00")
        self.pending(JAN, "300.00")
        self.paid(JAN, "200.00", entry_type="expense")

        rows = {(row["type"], row["name"]): row for row in cashflow.category_totals(self.owner, 2027, 1)}

        caixa = rows[("income", "Caixa")]
        self.assertEqual(caixa["realized"], Decimal("500.00"))
        self.assertEqual(caixa["forecast"], Decimal("800.00"))
        impostos = rows[("expense", "Impostos")]
        self.assertEqual(impostos["realized"], Decimal("200.00"))
        self.assertEqual(impostos["forecast"], Decimal("200.00"))


class CashFlowPermissionTests(CashFlowBase):
    def test_a_non_owner_gets_forbidden_on_every_rule(self):
        with self.assertRaises(Forbidden):
            cashflow.month_cash_flow(self.manager, 2027, 1)
        with self.assertRaises(Forbidden):
            cashflow.set_opening_balance(self.manager, 2027, 1, Decimal("10"))
        with self.assertRaises(Forbidden):
            cashflow.category_totals(self.manager, 2027, 1)


class CashFlowViewTests(CashFlowBase):
    def test_the_owner_sees_nd_until_a_balance_is_typed(self):
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("finance_cash_flow"), {"month": "2027-01"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "N/D")
        self.assertContains(response, "There is no opening balance to carry yet.")

    def test_posting_a_balance_saves_it_and_redirects_to_the_month(self):
        self.client.force_login(self.owner.user)

        response = self.client.post(
            reverse("finance_opening_balance"), {"month": "2027-01", "amount": "1.500,00"}
        )

        self.assertRedirects(response, reverse("finance_cash_flow") + "?month=2027-01")
        self.assertEqual(cashflow.opening_balance(self.owner, 2027, 1), ("typed", Decimal("1500.00")))

    def test_a_manager_gets_forbidden_on_the_cash_flow_and_the_balance(self):
        self.client.force_login(self.manager.user)

        self.assertEqual(self.client.get(reverse("finance_cash_flow")).status_code, 403)
        response = self.client.post(reverse("finance_opening_balance"), {"month": "2027-01", "amount": "10"})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(FinanceEntry.objects.exists())

    def test_the_entries_tab_shows_the_opening_balance(self):
        self.client.force_login(self.owner.user)
        cashflow.set_opening_balance(self.owner, 2027, 1, Decimal("1000.00"))

        response = self.client.get(reverse("finance_entries"), {"month": "2027-01"})

        self.assertContains(response, "R$ 1.000,00")
