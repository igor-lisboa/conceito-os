
"""Chips on the content form (DLV-010, DLV-032): networks and assignees are checkbox chips, the format is a radio group.

Cites PRO-046 (networks), PRO-047 (one format), PRO-049 (assignees), D-56, D-57, D-59.
"""

import re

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

    def test_networks_and_assignees_are_checkbox_chips_and_format_is_a_radio_group(self):
        response = self.client.get(reverse("content_create"))
        self.assertContains(response, 'form-chip-group', count=3)
        self.assertContains(response, 'type="checkbox" name="networks"')
        self.assertContains(response, 'type="checkbox" name="assignees"')
        self.assertContains(response, 'type="radio" name="content_format"')

    def test_the_format_first_choice_is_preselected(self):
        response = self.client.get(reverse("content_create"))
        # The radio tag also carries the PRO-056 format map, so check its attributes without their order.
        tag = re.search(r'<input [^>]*id="id_content_format_0"[^>]*>', response.content.decode()).group(0)
        for attribute in ('value="static"', "required", "checked"):
            self.assertIn(attribute, tag)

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
                "content_format": "reels",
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
