"""Undo of a client's own approval within the undo time (D-126, D-142, POR-013). A request for changes cannot be undone.

Only a signed-in client person can undo (D-142, answer 11B). Link visitors can approve or ask for changes, not undo.
"""

import datetime as dt
from unittest import mock

from django.test import Client as HttpClient
from django.urls import reverse
from django.utils import timezone

from apps.core.actors import actor_for
from apps.core.exceptions import DomainError
from apps.portal import links
from apps.portal.tests.test_review_page import UA, ReviewTestBase
from apps.production.domain.content import UNDO_WINDOW
from apps.production.domain.states import ContentState


class UndoClientApprovalTests(ReviewTestBase):
    def setUp(self):
        super().setUp()
        self.started = timezone.now()
        self.service.clock = lambda: self.started
        self.person_actor = actor_for(self.person)

    def approve(self, piece):
        self.service.decide_client(self.person_actor, piece.pk, approve=True)

    def test_the_client_can_undo_her_approval_within_the_window(self):
        # POR-013, D-142: 2 minutes
        self.approve(self.bakery_piece)
        self.assertEqual(self.state_of(self.bakery_piece), ContentState.APPROVED)

        self.service.clock = lambda: self.started + dt.timedelta(seconds=30)
        self.service.undo_client_approval(self.person_actor, self.bakery_piece.pk)

        self.assertEqual(self.state_of(self.bakery_piece), ContentState.CLIENT_REVIEW)

    def test_the_undo_is_refused_after_the_window(self):
        self.approve(self.bakery_piece)
        self.service.clock = lambda: self.started + UNDO_WINDOW + dt.timedelta(seconds=1)

        with self.assertRaises(DomainError):
            self.service.undo_client_approval(self.person_actor, self.bakery_piece.pk)
        self.assertEqual(self.state_of(self.bakery_piece), ContentState.APPROVED)

    def test_a_request_for_changes_cannot_be_undone(self):
        self.service.decide_client(self.person_actor, self.bakery_piece.pk, approve=False, comment="Trocar a foto")
        state_before = self.state_of(self.bakery_piece)

        with self.assertRaises(DomainError):
            self.service.undo_client_approval(self.person_actor, self.bakery_piece.pk)
        self.assertEqual(self.state_of(self.bakery_piece), state_before)

    def test_there_is_nothing_to_undo_without_an_approval(self):
        with self.assertRaises(DomainError):
            self.service.undo_client_approval(self.person_actor, self.bakery_piece.pk)


class SignedInUndoPageTests(ReviewTestBase):
    """The signed-in client person sees and uses the undo on the review page (D-142, POR-013)."""

    def setUp(self):
        super().setUp()
        self.client.force_login(self.person.user)
        self.undo_url = reverse("portal_review_undo", args=[self.bakery_piece.pk])

    def approve_by_page(self):
        self.client.post(reverse("portal_review_decision", args=[self.bakery_piece.pk]), {"decision": "approve"})

    def test_the_signed_in_client_undoes_her_approval_from_the_page(self):
        self.approve_by_page()

        page = self.client.get(reverse("portal_list"), {"tab": "approved"})
        self.assertContains(page, "Undo my approval")

        response = self.client.post(self.undo_url)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.state_of(self.bakery_piece), ContentState.CLIENT_REVIEW.value)

    def test_the_undo_button_is_gone_after_the_window_on_the_page(self):
        self.approve_by_page()

        later = timezone.now() + UNDO_WINDOW + dt.timedelta(seconds=5)
        with mock.patch("apps.portal.review.timezone.now", return_value=later):
            page = self.client.get(reverse("portal_list"), {"tab": "approved"})

        self.assertNotContains(page, "Undo my approval")


class LinkVisitorCannotUndoTests(ReviewTestBase):
    """Link visitors cannot undo their approval, even inside the window (D-142, answer 11B)."""

    def setUp(self):
        super().setUp()
        self.link = links.create_link(self.owner, self.bakery)
        self.page_url = reverse("approval_link_page", args=[self.link.token])
        self.decide_url = reverse("approval_link_decide", args=[self.link.token, self.bakery_piece.pk])
        self.visitor = HttpClient()  # not signed in

    def test_a_link_visitor_gets_no_undo_after_approving(self):
        self.visitor.post(self.decide_url, {"decision": "approve", "typed_name": "Ana"}, HTTP_USER_AGENT=UA)
        self.assertEqual(self.state_of(self.bakery_piece), ContentState.APPROVED.value)

        page = self.visitor.get(self.page_url, HTTP_USER_AGENT=UA)

        self.assertNotContains(page, "Undo my approval")
        self.assertNotContains(page, "review-undo")

    def test_there_is_no_link_undo_address(self):
        self.visitor.post(self.decide_url, {"decision": "approve", "typed_name": "Ana"}, HTTP_USER_AGENT=UA)
        undo_address = f"/review/{self.link.token}/undo/{self.bakery_piece.pk}/"

        response = self.visitor.post(undo_address, HTTP_USER_AGENT=UA)

        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.state_of(self.bakery_piece), ContentState.APPROVED.value)
