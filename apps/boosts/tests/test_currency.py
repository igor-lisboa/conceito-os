"""Money in its own currency (UXC-57, D-130): each amount keeps its currency, totals are per currency, never added.

No conversion and no exchange rate. The list of currencies is a Claude's call (PROPOSAL, apps/core/currency.py).
"""

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from django.test import TestCase
from django.urls import reverse

from apps.boosts import metrics, services
from apps.clients.models import Client
from apps.core.currency import Currency, format_money
from apps.core.exceptions import DomainError
from apps.core.testing import make_organization, make_owner


class CurrencyTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.padaria = Client.objects.create(organization=self.agency, name="Padaria")
        self.client.force_login(self.owner.user)

    def create(self, **values):
        base = {"date": date(2027, 6, 10), "client_pk": str(self.padaria.pk), "metric": "clicks", "status": "analysis"}
        return services.create_boost(self.owner, **{**base, **values})

    def test_a_new_boost_is_in_reais_by_default(self):
        boost = self.create(budget=Decimal("1500.00"))

        self.assertEqual(boost.budget_currency, "BRL")
        self.assertEqual(boost.spent_currency, "BRL")

    def test_each_amount_keeps_its_own_currency(self):
        boost = self.create(budget=Decimal("500"), budget_currency="USD", spent=Decimal("120"), spent_currency="EUR")

        boost.refresh_from_db()
        self.assertEqual((boost.budget_currency, boost.spent_currency), ("USD", "EUR"))

    def test_an_unknown_currency_is_refused(self):
        with self.assertRaises(DomainError):
            self.create(budget=Decimal("10"), budget_currency="XXX")

    def test_totals_are_one_line_per_currency_and_never_added(self):
        rows = [
            SimpleNamespace(budget=Decimal("100"), budget_currency="BRL", spent=None, spent_currency="BRL",
                            new_results=None),
            SimpleNamespace(budget=Decimal("50"), budget_currency="USD", spent=None, spent_currency="USD",
                            new_results=None),
        ]

        figures = metrics.totals(rows)

        self.assertEqual(figures["budget"], {"BRL": Decimal("100"), "USD": Decimal("50")})

    def test_the_list_shows_each_amount_with_its_symbol_and_the_totals_per_currency(self):
        self.create(budget=Decimal("500"), budget_currency="USD", date=date(2027, 6, 2))
        self.create(budget=Decimal("100"), budget_currency="BRL", date=date(2027, 6, 3))

        response = self.client.get(reverse("boosts_list") + "?month=2027-06")

        self.assertContains(response, "US$ 500,00")
        self.assertContains(response, "R$ 100,00")
        self.assertContains(response, "R$ 100,00<br>US$ 500,00")

    def test_format_money_uses_pt_br_separators_and_the_symbol(self):
        self.assertEqual(format_money(Decimal("1234.5"), Currency.BRL.value), "R$ 1.234,50")
        self.assertEqual(format_money(Decimal("1234.5"), Currency.USD.value), "US$ 1.234,50")
