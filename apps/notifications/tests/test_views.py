import uuid

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client
from apps.core.actors import actor_for
from apps.core.testing import make_membership, make_organization, make_owner
from apps.notifications.adapters import kinds_for
from apps.notifications.models import KIND_MESSAGES, Notification
from apps.production.composition import build_content_service
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.tests.post_data import PLANNED_FOR

CONTENT_ID = uuid.UUID("6f1c2a4e-9b3d-4e8f-8a7c-1d2e3f4a5b6c")


class NotificationInboxTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.user = self.owner.user
        self.note = Notification.objects.create(
            organization=self.agency,
            recipient=self.user,
            kind="internal_review",
            params={"title": "Post", "client": "Padaria"},
            url=f"/content/{CONTENT_ID}/",
            event_key="e1",
        )

    def test_inbox_lists_my_notifications_with_the_translated_message(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("notification_list"))
        self.assertContains(response, "“Post” for Padaria is ready for internal review.")

    def test_others_notifications_are_not_listed(self):
        stranger = make_membership(self.agency, Role.CREATIVE)
        self.client.force_login(stranger.user)
        response = self.client.get(reverse("notification_list"))
        self.assertNotContains(response, "is ready for internal review")

    def test_opening_a_notification_marks_it_read_and_goes_to_the_item(self):
        client = Client.objects.create(organization=self.agency, name="Padaria")
        piece = build_content_service().create(
            actor_for(self.owner), client_id=client.pk, title="Post", networks=["instagram"],
            content_format=ContentFormat.FEED.value,
            assignee_ids=[self.user.pk], planned_for=PLANNED_FOR, version=VersionData(caption="Legenda"),
        )
        self.note.url = f"/content/{piece}/"
        self.note.save()
        self.client.force_login(self.user)
        response = self.client.get(reverse("notification_open", args=[self.note.pk]))

        self.assertRedirects(response, self.note.url)
        self.note.refresh_from_db()
        self.assertFalse(self.note.is_unread)

    def test_the_notification_of_a_post_that_is_gone_says_so_instead_of_page_not_found(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("notification_open", args=[self.note.pk]), follow=True)

        self.assertRedirects(response, reverse("notification_list"))
        self.assertContains(response, "This post is not available.")

    def test_each_role_chooses_only_among_what_can_reach_it(self):  # NTF-005
        def offered(role):
            return set(kinds_for(role.value))

        self.assertIn("strategy_sent", offered(Role.CLIENT))
        self.assertNotIn("strategy_sent", offered(Role.OWNER))
        self.assertIn("entry_overdue", offered(Role.OWNER))
        self.assertNotIn("entry_overdue", offered(Role.ACCOUNT_MANAGER))
        self.assertIn("briefing_sent", offered(Role.ACCOUNT_MANAGER))
        for role in (Role.CREATIVE, Role.FREELANCER):
            self.assertFalse({"briefing_sent", "strategy_approved", "entry_overdue"} & offered(role))
            self.assertIn("piece_assigned", offered(role))
        everybody = set().union(*(offered(role) for role in Role))
        self.assertEqual(everybody, set(KIND_MESSAGES))  # nobody loses a switch

    def test_someone_else_cannot_open_my_notification(self):
        stranger = make_membership(self.agency, Role.CREATIVE)
        self.client.force_login(stranger.user)
        response = self.client.get(reverse("notification_open", args=[self.note.pk]))
        self.assertEqual(response.status_code, 404)

    def test_mark_all_as_read(self):
        self.client.force_login(self.user)
        self.client.post(reverse("notification_read_all"))
        self.assertFalse(Notification.objects.filter(recipient=self.user, read_at__isnull=True).exists())

    def test_navigation_shows_the_unread_count(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("home"))
        self.assertContains(response, "Notifications (1)")
