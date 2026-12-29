
"""Chips on the content form (DLV-010, DLV-032, D-170): networks, formats and assignees are checkbox chips.

Cites PRO-046 (networks), PRO-047 (formats of each network), PRO-049 (assignees), D-56, D-57, D-59.
"""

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

    def test_networks_formats_and_assignees_are_checkbox_chips(self):
        response = self.client.get(reverse("content_create"))
        self.assertContains(response, 'form-chip-group', count=3)
        self.assertContains(response, 'type="checkbox" name="networks"')
        self.assertContains(response, 'type="checkbox" name="assignees"')
        self.assertContains(response, 'type="checkbox" name="formats"')

    def test_no_format_is_chosen_for_the_person(self):
        response = self.client.get(reverse("content_create"))
        self.assertNotRegex(response.content.decode(), r'name="formats"[^>]*checked')

    def test_every_network_is_offered(self):
        response = self.client.get(reverse("content_create"))
        for network in ("instagram", "facebook", "tiktok", "youtube", "linkedin"):
            self.assertContains(response, f'name="networks" value="{network}"')

    def test_several_networks_and_assignees_create_the_piece(self):
        response = self.client.post(
            reverse("content_create"),
            {
                "client": self.bakery.pk,
                "title": "Chips",
                "networks": ["tiktok", "instagram"],
                "formats": ["tiktok:reels", "instagram:reels"],
                "assignees": [self.owner.user.pk],
                "planned_for": "2026-12-20T12:00",
                "caption": "x",
            },
        )
        self.assertEqual(response.status_code, 302)
        item = ContentItem.objects.get(title="Chips")
        self.assertEqual(
            sorted(item.networks.values_list("network", flat=True)), ["instagram", "tiktok"]
        )
        self.assertEqual(list(item.assignees.values_list("pk", flat=True)), [self.owner.user.pk])

    def test_responsible_people_are_an_avatar_picker(self):
        response = self.client.get(reverse("content_create"))
        self.assertContains(response, 'class="owner-chip"')
        self.assertNotContains(response, "No one yet")
