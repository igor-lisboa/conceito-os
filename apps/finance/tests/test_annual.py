"""Annual view (DLV-075; FIN-026). The figures are hand-calculated; every amount is in reais."""

from datetime import date
from decimal import Decimal

from django.urls import reverse

from apps.accounts.roles import Role
from apps.core.exceptions import Forbidden
from apps.core.testing import make_membership
from apps.finance import annual, cashflow

from .test_cash_flow import CashFlowBase

JAN = date(2027, 1, 10)
FEB = date(2027, 2, 10)
MAR = date(2027, 3, 10)


class AnnualRulesTests(CashFlowBase):
    def setUp(self):
        super().setUp()
        cashflow.set_opening_balance(self.owner, 2027, 1, Decimal("1000.00"))
        self.paid(JAN, "500.00")
        self.paid(JAN, "200.00", entry_type="expense")
        self.pending(JAN, "300.00")
        self.paid(MAR, "100.00")

    def test_each_month_carries_the_realized_closing_like_the_cash_flow_tab(self):
        rows = annual.year_rows(self.owner, 2027)

        jan, feb, mar = rows[0], rows[1], rows[2]
        self.assertEqual(jan["realized"]["closing"], Decimal("1300.00"))
        self.assertEqual(jan["forecast"]["closing"], Decimal("1600.00"))
        self.assertEqual(feb["realized"]["opening"], Decimal("1300.00"))
        self.assertEqual(feb["realized"]["closing"], Decimal("1300.00"))
        self.assertEqual(mar["realized"]["closing"], Decimal("1400.00"))

    def test_the_year_totals_are_the_sum_of_the_months(self):
        totals = annual.year_totals(annual.year_rows(self.owner, 2027))

        self.assertEqual(totals["realized"]["income"], Decimal("600.00"))
        self.assertEqual(totals["realized"]["expense"], Decimal("200.00"))
        self.assertEqual(totals["realized"]["profit"], Decimal("400.00"))
        self.assertEqual(totals["realized"]["closing"], Decimal("1400.00"))
        self.assertEqual(totals["forecast"]["income"], Decimal("900.00"))
        self.assertEqual(totals["forecast"]["profit"], Decimal("700.00"))

    def test_a_year_before_any_typed_balance_is_nd_everywhere(self):
        rows = annual.year_rows(self.owner, 2026)
        totals = annual.year_totals(rows)

        self.assertTrue(all(row["realized"]["closing"] is None for row in rows))
        self.assertIsNone(totals["realized"]["closing"])
        self.assertIsNone(totals["forecast"]["closing"])
        self.assertEqual(totals["realized"]["income"], Decimal("0.00"))

    def test_a_non_owner_is_forbidden(self):
        with self.assertRaises(Forbidden):
            annual.year_rows(self.manager, 2027)


class AnnualViewTests(CashFlowBase):
    def test_the_owner_sees_the_table_and_the_totals(self):
        cashflow.set_opening_balance(self.owner, 2027, 1, Decimal("1000.00"))
        self.paid(JAN, "500.00")
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("finance_annual"), {"year": "2027"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Year totals")
        self.assertContains(response, "R$ 1.500,00")  # realized closing in January
        self.assertContains(response, "Month by month")

    def test_a_manager_gets_forbidden(self):
        self.client.force_login(self.manager.user)

        self.assertEqual(self.client.get(reverse("finance_annual")).status_code, 403)

    def test_a_client_person_gets_forbidden(self):  # FIN-007
        person = make_membership(self.agency, Role.CLIENT, username="cliente-fin")
        self.client.force_login(person.user)

        self.assertEqual(self.client.get(reverse("finance_annual")).status_code, 403)
        self.assertEqual(self.client.get(reverse("finance_cash_flow")).status_code, 403)
