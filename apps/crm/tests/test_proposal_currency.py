"""A proposal is written in one of the company's currencies (ONB-018, D-195)."""

from django.test import TestCase
from django.urls import reverse

from apps.core.testing import make_organization, make_owner
from apps.crm.models import Proposal


class ProposalCurrencyTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.agency.currencies = ["USD", "BRL"]
        self.agency.save()
        self.client.force_login(make_owner(self.agency).user)

    def post(self, **data):
        return self.client.post(
            reverse("proposal_create"), {"title": "Plano", "amount": "1500.50", "status": "draft", **data})

    def test_the_form_offers_the_companys_currencies_and_starts_in_the_first(self):
        field = self.client.get(reverse("proposal_create")).context["form"].fields["currency"]
        self.assertEqual([code for code, _label in field.choices], ["USD", "BRL"])
        self.assertEqual(field.initial, "USD")

    def test_the_chosen_currency_is_saved_and_shown(self):
        self.post(currency="BRL")
        self.assertEqual(Proposal.objects.get().currency, "BRL")
        self.assertContains(self.client.get(reverse("proposal_list")), "R$ 1.500,50")

    def test_without_a_choice_the_first_currency_is_used(self):
        self.post()
        self.assertContains(self.client.get(reverse("proposal_list")), "US$ 1.500,50")

    def test_a_currency_the_company_does_not_use_is_refused(self):
        self.assertEqual(self.post(currency="EUR").status_code, 200)
        self.assertFalse(Proposal.objects.exists())
