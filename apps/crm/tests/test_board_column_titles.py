"""The CRM board column titles are translated on the page (CRM-001, D-74; UI flow test 2026-12-23, finding 6).

The stage names are English in the domain. The web edge translates them, so pt-BR users see pt-BR titles.
"""

from django.test import TestCase
from django.urls import reverse
from django.utils import translation

from apps.core.testing import make_organization, make_owner

PT_TITLES = ["Entrar em contato", "Frio", "Morno", "Quente", "Contrato fechado", "Declinou"]


class BoardColumnTitlesTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client.force_login(self.owner.user)

    def test_the_titles_follow_the_language_of_the_page(self):
        with translation.override("pt-br"):
            response = self.client.get(reverse("lead_board"), HTTP_ACCEPT_LANGUAGE="pt-br")

        titles = [str(title) for _stage, _leads, title, _total in response.context["columns"]]
        self.assertEqual(titles, PT_TITLES)
        self.assertNotContains(response, ">To contact<")

    def test_the_titles_are_english_in_english(self):
        with translation.override("en"):
            response = self.client.get(reverse("lead_board"))

        titles = [str(title) for _stage, _leads, title, _total in response.context["columns"]]
        self.assertEqual(titles, ["To contact", "Cold", "Warm", "Hot", "Contract signed", "Declined"])
