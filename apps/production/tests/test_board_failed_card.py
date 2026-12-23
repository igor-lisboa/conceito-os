"""A failed publication shows on its board card with its reason (PRO-053, D-85, MVP acceptance row).

The card says 'Publishing failed' and gives the reason; other cards show no failure text.
"""

from django.test import TestCase
from django.urls import reverse

from apps.clients.models import Client
from apps.core.actors import actor_for
from apps.core.testing import make_organization, make_owner
from apps.production.composition import build_content_service
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.models import ContentItem
from apps.production.tests.post_data import PLANNED_FOR

REASON = "Token da rede expirou"


class FailedCardTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client_record = Client.objects.create(organization=self.agency, name="Padaria")
        self.service = build_content_service()
        self.failed_id = self._create("Post que falhou")
        self.draft_id = self._create("Rascunho tranquilo")
        ContentItem.objects.filter(pk=self.failed_id).update(state="failed", failure_reason=REASON)
        self.client.force_login(self.owner.user)

    def _create(self, title):
        return self.service.create(
            actor_for(self.owner),
            client_id=self.client_record.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title=title,
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Legenda"),
        )

    def _card(self, response, pk):
        return response.content.decode().split(f'data-content-id="{pk}"')[1].split("</a>")[0]

    def test_a_failed_card_says_publishing_failed_and_gives_the_reason(self):
        response = self.client.get(reverse("content_board"))

        card = self._card(response, self.failed_id)
        self.assertIn("Publishing failed", card)
        self.assertIn(REASON, card)

    def test_a_card_without_a_failure_shows_no_failure_text(self):
        response = self.client.get(reverse("content_board"))

        card = self._card(response, self.draft_id)
        self.assertNotIn("Publishing failed", card)
        self.assertNotIn(REASON, card)
