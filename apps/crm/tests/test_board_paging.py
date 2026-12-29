"""The CRM board pages each column (Igor, 2026-12-28): a column shows its total and pages through every lead."""

from django.test import TestCase
from django.urls import reverse

from apps.core.pagination import LIST_PAGE_SIZE
from apps.core.testing import make_organization, make_owner
from apps.crm.models import Lead, LeadStage


class BoardPagingTests(TestCase):
    def setUp(self):
        self.agency = make_organization("Agência Sol")
        self.owner = make_owner(self.agency)
        self.client.force_login(self.owner.user)
        for number in range(LIST_PAGE_SIZE + 5):
            Lead.objects.create(organization=self.agency, name=f"Lead {number:02d}", stage=LeadStage.HOT.value)

    def column(self, response):
        return next(
            (column["stage"], column["leads"], column["total"]) for column in response.context["columns"]
            if column["stage"] == LeadStage.HOT
        )

    def test_the_column_shows_its_total_and_the_first_page(self):
        response = self.client.get(reverse("lead_board"))

        _stage, leads, total = self.column(response)
        self.assertEqual(total, LIST_PAGE_SIZE + 5)
        self.assertEqual(len(leads.object_list), LIST_PAGE_SIZE)

    def test_the_next_page_of_the_column_holds_the_rest(self):
        response = self.client.get(reverse("lead_board"), {f"{LeadStage.HOT.value}_page": 2})

        _stage, leads, _total = self.column(response)
        self.assertEqual(len(leads.object_list), 5)
        self.assertEqual(leads.number, 2)

    def test_another_column_stays_on_its_first_page(self):
        response = self.client.get(reverse("lead_board"), {f"{LeadStage.HOT.value}_page": 2})

        cold = next(column["leads"] for column in response.context["columns"] if column["stage"] == LeadStage.COLD)
        self.assertEqual(cold.number, 1)
