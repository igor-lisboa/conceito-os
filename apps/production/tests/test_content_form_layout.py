"""The content form: media link optional, planned date panel closed by default, board cards with essentials."""

from django.test import TestCase
from django.urls import reverse

from apps.clients.models import Client, ClientAccess
from apps.core.testing import make_organization, make_owner
from apps.production.models import ContentItem


class ContentFormLayoutTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client_record = Client.objects.create(organization=self.agency, name="Padaria")
        ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=self.owner)
        self.client.force_login(self.owner.user)

    def create(self, **extra):
        data = {
            "client": self.client_record.pk,
            "title": "Post sem mídia",
            "networks": ["instagram"],
            "assignees": [self.owner.user.pk],
            "planned_for": "2026-12-20T12:00",
            "formats": ["instagram:static"],
            "caption": "Legenda",
        }
        data.update(extra)
        return self.client.post(reverse("content_create"), data)

    def test_a_piece_can_be_created_without_a_media_link(self):
        response = self.create(media_url="")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(ContentItem.objects.filter(title="Post sem mídia").exists())

    def test_the_media_link_field_says_it_is_optional(self):
        response = self.client.get(reverse("content_create"))

        self.assertContains(response, "Media link (optional)")

    def test_the_planned_date_panel_is_closed_until_the_person_opens_it(self):
        self.create(media_url="")
        item = ContentItem.objects.get(title="Post sem mídia")

        response = self.client.get(reverse("content_detail", args=[item.pk]))

        self.assertContains(response, '<details class="card planned-date-panel">')
        self.assertNotContains(response, '<details class="card planned-date-panel" open')

    def test_board_cards_show_the_channel_and_the_client(self):
        self.create(media_url="")

        response = self.client.get(reverse("content_board"))

        self.assertContains(response, "board-channel")
        self.assertContains(response, "board-client")
        self.assertContains(response, "Padaria")
