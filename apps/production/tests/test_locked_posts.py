"""A page offers only what the server accepts: scheduled and published posts, and what a creative may do (UXC-47)."""

import datetime as dt

from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.clients.models import ClientAccess
from apps.core.actors import actor_for
from apps.core.testing import make_membership
from apps.portal.tests.test_review_page import ReviewTestBase


class LockedPostTests(ReviewTestBase):
    def setUp(self):
        super().setUp()
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.creative)
        self.service.decide_client(actor_for(self.person), self.bakery_piece.pk, approve=True)
        self.edit = reverse("content_edit", args=[self.bakery_piece.pk])

    def schedule(self):
        self.service.schedule(
            actor_for(self.owner), self.bakery_piece.pk, when=timezone.now() + dt.timedelta(days=3))

    def test_a_scheduled_post_says_why_the_text_cannot_change(self):
        self.schedule()
        self.client.force_login(self.owner.user)

        for page in (reverse("content_detail", args=[self.bakery_piece.pk]), self.edit, f"{self.edit}?tab=media"):
            response = self.client.get(page)
            self.assertContains(response, "Remove the schedule before editing the content.")
            self.assertNotContains(response, 'name="confirmed" value="1"')
        self.assertNotContains(self.client.get(f"{self.edit}?tab=media"), 'name="media_url"')

    def test_the_internal_fields_of_a_scheduled_post_still_save_and_nothing_else_changes(self):
        self.schedule()
        self.client.force_login(self.owner.user)

        self.client.post(self.edit, {
            "tab": "information", "title": "Outro título", "caption": "Outra legenda", "card_text": "texto novo",
            "assignees": [self.owner.user_id],
        })

        self.bakery_piece.refresh_from_db()
        self.assertEqual(self.bakery_piece.card_text, "texto novo")
        self.assertEqual(self.bakery_piece.title, "Pão de queijo")
        self.assertEqual(self.bakery_piece.versions.count(), 1)

    def test_a_creative_is_not_asked_for_what_only_a_manager_decides(self):
        self.client.force_login(self.creative.user)

        response = self.client.get(f"{self.edit}?tab=status")

        self.assertNotContains(response, 'name="approvers"')
        self.assertNotContains(response, 'name="scheduled_for"')
        page = self.client.get(reverse("content_detail", args=[self.bakery_piece.pk]))
        self.assertContains(page, "Approved. An owner or account manager schedules it.")
