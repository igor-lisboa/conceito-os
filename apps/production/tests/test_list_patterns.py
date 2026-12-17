"""Shared list patterns (DLV-010): the piece count in the header, "Clear filters" only when a filter is set,
and the empty state with its next step on the content list."""

from django.test import TestCase
from django.urls import reverse

from apps.clients.models import Client
from apps.core.actors import actor_for
from apps.core.testing import make_organization, make_owner
from apps.production.composition import build_content_service
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.tests.post_data import PLANNED_FOR


class ContentListPatternsTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client.force_login(self.owner.user)
        self.url = reverse("content_list")
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")

    def make_piece(self, title):
        build_content_service().create(
            actor_for(self.owner),
            client_id=self.bakery.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title=title,
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="x"),
        )

    def test_empty_list_shows_empty_state_and_no_clear_filters(self):
        response = self.client.get(self.url)
        self.assertContains(response, "No content found.")
        self.assertContains(response, 'class="card empty-state"')
        self.assertNotContains(response, "Clear filters")
        self.assertContains(response, "0 pieces")

    def test_counter_uses_singular_and_plural(self):
        self.make_piece("Um")
        self.assertContains(self.client.get(self.url), "1 piece<")
        self.make_piece("Dois")
        self.assertContains(self.client.get(self.url), "2 pieces<")

    def test_clear_filters_only_when_a_filter_is_set(self):
        self.make_piece("Um")
        self.assertNotContains(self.client.get(self.url), "Clear filters")
        response = self.client.get(self.url, {"client": self.bakery.pk})
        self.assertContains(response, "Clear filters")

    def test_board_columns_show_their_piece_count(self):
        response = self.client.get(reverse("content_board"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "0 pieces</small>")

    def test_board_links_to_the_list_view(self):
        response = self.client.get(reverse("content_board"))
        self.assertContains(response, 'href="' + reverse("content_list") + '"')
        self.assertContains(response, "List view")
