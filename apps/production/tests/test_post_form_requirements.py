"""A post form needs a client, title, planned date, a network, a format and a person responsible.
(PRO-046, PRO-047, D-58).

The rules are checked through the create page, so the message a person sees is the one tested.
The format is a required choice: a post without one is not saved.
"""

from django.test import TestCase
from django.urls import reverse

from apps.clients.models import Client
from apps.core.testing import make_organization, make_owner
from apps.production.domain.content import ContentFormat
from apps.production.models import ContentItem, ContentVersion
from apps.production.tests.post_data import PLANNED_FOR


class PostFormRequirementTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.client.force_login(self.owner.user)

    def payload(self, **overrides):
        data = {
            "client": self.bakery.pk,
            "title": "Carrossel",
            "planned_for": PLANNED_FOR.strftime("%Y-%m-%dT%H:%M"),
            "networks": ["instagram"],
            "content_format": ContentFormat.CAROUSEL.value,
            "assignees": [self.owner.user_id],
            "caption": "Legenda",
        }
        data.update(overrides)
        return {key: value for key, value in data.items() if value is not None}

    def test_a_post_without_a_format_is_not_saved(self):
        response = self.client.post(reverse("content_create"), self.payload(content_format=None))

        self.assertEqual(response.status_code, 200)
        self.assertIn("content_format", response.context["form"].errors)
        self.assertFalse(ContentItem.objects.filter(title="Carrossel").exists())

    def test_the_media_link_is_optional(self):
        """PRO-018: a post is saved without a media link."""
        response = self.client.post(reverse("content_create"), self.payload(media_url=""))

        self.assertEqual(response.status_code, 302)
        version = ContentVersion.objects.get(content__title="Carrossel")
        self.assertEqual(version.media_url, "")

    def test_a_complete_post_is_saved(self):
        response = self.client.post(reverse("content_create"), self.payload())

        self.assertEqual(response.status_code, 302)
        self.assertTrue(ContentItem.objects.filter(title="Carrossel").exists())
