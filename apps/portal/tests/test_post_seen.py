"""Who saw a post on the review page, signed in or through the approval link (POR-027, PRO-045, D-177)."""

from datetime import timedelta

from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone

from apps.core.actors import actor_for
from apps.portal import links
from apps.production.domain.content import VersionData
from apps.production.models import ApprovalView
from apps.production.post_views import SAME_VISIT, seen_counts

from .test_review_page import ReviewTestBase


class SeenBase(ReviewTestBase):
    def setUp(self):
        super().setUp()
        cache.clear()

    def team_page(self, tab=None):
        self.client.force_login(self.owner.user)
        if tab:
            return self.client.get(reverse("content_edit", args=[self.bakery_piece.pk]), {"tab": tab})
        return self.client.get(reverse("content_detail", args=[self.bakery_piece.pk]))


class SignedInSeenTests(SeenBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.person.user)

    def seen(self, *pieces):
        return self.client.post(reverse("portal_seen"), {"post": [piece.pk for piece in pieces]})

    def test_opening_the_page_alone_records_nothing(self):
        page = self.client.get(reverse("portal_list"))

        self.assertContains(page, f'data-seen-url="{reverse("portal_seen")}"')
        self.assertContains(page, f'data-post="{self.bakery_piece.pk}"')
        self.assertFalse(ApprovalView.objects.exists())

    def test_a_post_that_was_read_is_recorded_for_the_current_version(self):
        self.assertEqual(self.seen(self.bakery_piece).status_code, 204)

        view = ApprovalView.objects.get()
        self.assertEqual((view.content_id, view.viewer), (self.bakery_piece.pk, self.person.user))
        self.assertEqual(view.version, self.bakery_piece.versions.order_by("-number").first())

    def test_reading_again_in_the_same_visit_is_one_row_and_later_is_another(self):
        self.seen(self.bakery_piece)
        self.seen(self.bakery_piece)
        self.assertEqual(ApprovalView.objects.count(), 1)

        ApprovalView.objects.update(created_at=timezone.now() - SAME_VISIT - timedelta(seconds=1))
        self.seen(self.bakery_piece)

        self.assertEqual(ApprovalView.objects.count(), 2)

    def test_a_post_of_another_client_and_a_broken_id_record_nothing(self):
        self.assertEqual(self.seen(self.clinic_piece).status_code, 204)
        self.assertEqual(self.client.post(reverse("portal_seen"), {"post": ["x"]}).status_code, 204)

        self.assertFalse(ApprovalView.objects.exists())

    def test_a_team_member_cannot_mark_a_post_as_seen(self):
        self.client.force_login(self.owner.user)

        self.assertEqual(self.seen(self.bakery_piece).status_code, 403)

    def test_a_decision_counts_as_seen(self):
        self.client.post(reverse("portal_review_decision", args=[self.bakery_piece.pk]), {"decision": "approve"})

        self.assertEqual(ApprovalView.objects.get().viewer, self.person.user)

    def test_the_team_sees_it_on_the_card_and_in_the_history(self):
        board = reverse("content_board")
        self.client.force_login(self.owner.user)
        self.assertContains(self.client.get(board), "Not seen by the client yet")
        self.client.force_login(self.person.user)
        self.seen(self.bakery_piece)

        self.client.force_login(self.owner.user)
        self.assertContains(self.client.get(board), "Seen by 1 person")
        history = self.team_page("status")
        self.assertContains(history, "Seen by the client")
        self.assertContains(history, "Version 1")

    def test_a_new_version_starts_unseen(self):
        self.seen(self.bakery_piece)
        self.service.add_version(actor_for(self.owner), self.bakery_piece.pk, VersionData(caption="Outra legenda"))

        self.assertEqual(seen_counts([self.bakery_piece.pk]), {})


class LinkSeenTests(SeenBase):
    def setUp(self):
        super().setUp()
        self.link = links.create_link(self.owner, self.bakery)
        self.address = reverse("approval_link_seen", args=[self.link.token])

    def seen(self, piece=None, name=""):
        piece = piece or self.bakery_piece
        return self.client.post(self.address, {"post": [piece.pk], "typed_name": name})

    def test_the_link_and_the_typed_name_are_kept(self):
        self.assertEqual(self.seen(name=" Maria ").status_code, 204)

        view = ApprovalView.objects.get()
        self.assertEqual((view.approval_link_id, view.typed_name, view.viewer), (self.link.pk, "Maria", None))
        page = self.team_page()
        self.assertContains(page, "Maria · via link")

    def test_a_visitor_with_no_name_is_someone_with_the_link(self):
        self.seen()

        self.assertContains(self.team_page(), "Someone with the approval link")

    def test_the_link_records_only_posts_of_its_client(self):
        self.seen(self.clinic_piece)

        self.assertFalse(ApprovalView.objects.exists())

    def test_a_revoked_link_and_a_client_that_asks_for_sign_in_record_nothing(self):
        self.bakery.approval_without_login = False
        self.bakery.save()
        self.assertEqual(self.seen().status_code, 403)

        links.revoke_link(self.owner, self.bakery)
        self.assertEqual(self.seen().status_code, 404)
        self.assertFalse(ApprovalView.objects.exists())

    def test_it_does_not_use_up_the_visits_and_has_its_own_limit(self):
        for _time in range(70):  # more than the 60 visits of an address
            self.seen()
        self.assertEqual(self.client.get(reverse("approval_link_page", args=[self.link.token])).status_code, 200)

        for _time in range(130):
            self.seen()
        self.assertEqual(self.seen().status_code, 429)

    def test_the_team_sees_who_approved_through_the_link(self):
        """PRO-044: a link approval has no account; its typed name was missing from the list."""
        self.client.post(
            reverse("approval_link_decide", args=[self.link.token, self.bakery_piece.pk]),
            {"decision": "approve", "typed_name": "Maria Souza"},
        )

        page = self.team_page()
        self.assertContains(page, "Maria Souza · Approval link")
