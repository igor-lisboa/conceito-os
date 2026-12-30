"""PRO-063: the new-post form in steps on a phone, and its "create and send" button. The steps: e2e/flow_team.py."""

from unittest import mock

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.exceptions import DomainError
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.application.content_service import ContentService
from apps.production.domain.states import ContentState
from apps.production.models import ContentItem


class FormStepsTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.client.force_login(self.owner.user)

    def create(self, **extra):
        data = {
            "client": self.bakery.pk, "title": "Fornada", "networks": ["instagram"], "formats": ["instagram:static"],
            "assignees": [self.owner.user.pk], "planned_for": "2030-01-20T10:00", "caption": "Pão quente", **extra,
        }
        return self.client.post(reverse("content_create"), data)

    def test_every_field_belongs_to_a_step_and_the_step_buttons_wait_for_the_script(self):
        page = self.client.get(reverse("content_create")).content.decode()

        first, *parts = page.split('data-step="')[0:]
        for name in ("client", "title", "caption", "media_url", "planned_for", "networks", "assignees", "campaign"):
            self.assertNotIn(f'name="{name}"', first)
            self.assertTrue(any(f'name="{name}"' in part for part in parts), name)
        self.assertIn("data-steps-next hidden", page)
        self.assertIn('value="1" data-steps-only hidden', page)

    def test_create_alone_leaves_a_draft(self):
        self.create()
        self.assertEqual(ContentItem.objects.get().state, ContentState.DRAFT)

    def test_create_and_send_ends_in_internal_review_and_opens_the_post(self):
        response = self.create(send_to_review="1")

        post = ContentItem.objects.get()
        self.assertEqual(post.state, ContentState.INTERNAL_REVIEW)
        self.assertRedirects(response, reverse("content_detail", args=[post.pk]))
        self.assertFalse(post.approvals.exists())  # sending is not approving

    def test_a_creative_can_send_the_post_they_made(self):
        creative = make_membership(self.agency, Role.CREATIVE, username="bia")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=creative)
        self.client.force_login(creative.user)

        self.create(send_to_review="1", assignees=[creative.user.pk])

        self.assertEqual(ContentItem.objects.get().state, ContentState.INTERNAL_REVIEW)

    def test_when_the_send_fails_the_post_is_kept_as_a_draft_and_the_reason_shows(self):
        original = ContentService.move_to

        def fail_at_the_end(service, actor, content_id, target):
            if target == ContentState.INTERNAL_REVIEW:
                raise DomainError("Write the title.")
            return original(service, actor, content_id, target)

        with mock.patch.object(ContentService, "move_to", fail_at_the_end):
            response = self.create(send_to_review="1")

        self.assertEqual(ContentItem.objects.get().state, ContentState.DRAFT)
        self.assertContains(self.client.get(response.url), "Write the title.")
