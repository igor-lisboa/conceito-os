"""Chips for channel and format on the content form (DLV-010): radio groups with the first choice preselected."""

from django.test import TestCase
from django.urls import reverse

from apps.clients.models import Client
from apps.core.testing import make_organization, make_owner
from apps.production.models import ContentItem


class ContentFormChipsTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client.force_login(self.owner.user)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")

    def test_channel_and_format_are_chip_radio_groups(self):
        response = self.client.get(reverse("content_create"))
        self.assertContains(response, 'form-chip-group', count=3)
        self.assertContains(response, 'type="radio" name="channel"')
        self.assertContains(response, 'type="radio" name="content_format"')

    def test_first_choice_is_preselected(self):
        response = self.client.get(reverse("content_create"))
        self.assertContains(response, 'value="instagram" id="id_channel_0" required checked')

    def test_chip_values_create_the_piece(self):
        response = self.client.post(
            reverse("content_create"),
            {
                "client": self.bakery.pk,
                "title": "Chips",
                "channel": "tiktok",
                "content_format": "reels",
                "caption": "x",
            },
        )
        self.assertEqual(response.status_code, 302)
        item = ContentItem.objects.get(title="Chips")
        self.assertEqual(item.channel, "tiktok")

    def test_responsible_person_is_an_avatar_picker(self):
        response = self.client.get(reverse("content_create"))
        self.assertContains(response, 'name="owner"')
        self.assertContains(response, 'class="owner-chip"')
        self.assertContains(response, "No one yet")
