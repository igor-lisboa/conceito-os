"""What a card of the lead board shows (CRM-019)."""

from django.test import TestCase
from django.urls import reverse

from apps.core.testing import make_organization, make_owner
from apps.crm.models import Lead


class LeadCardTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client.force_login(self.owner.user)

    def add(self, name, **data):
        return Lead.objects.create(organization=self.agency, name=name, stage="cold", **data)

    def test_it_shows_source_contact_fit_and_owner(self):
        self.add("Padaria", source="instagram", contact="@padaria", fit="high", owner=self.owner)
        page = self.client.get(reverse("lead_board"))
        self.assertContains(page, "<small>Instagram · @padaria</small>", html=True)
        self.assertContains(page, 'data-fit="high"')
        self.assertContains(page, f"Owner: {self.owner.user.email}")

    def test_the_stage_form_is_there_for_the_keyboard_but_closed(self):
        """CRM-015."""
        self.add("Padaria")
        page = self.client.get(reverse("lead_board"))
        self.assertContains(page, '<details class="lead-move">')
        self.assertContains(page, 'class="lead-stage-form"')

    def test_more_cards_need_no_more_queries(self):
        self.add("A", owner=self.owner)
        url = reverse("lead_board")
        self.client.get(url)
        before = self.count(url)
        for name in "BCDE":
            self.add(name, owner=self.owner)
        self.assertEqual(self.count(url), before)

    def count(self, url):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        with CaptureQueriesContext(connection) as queries:
            self.client.get(url)
        return len(queries)
