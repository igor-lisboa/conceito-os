"""Undo of a client's own approval within the undo time (D-126, POR-013). A request for changes cannot be undone."""

import datetime as dt

from django.utils import timezone

from apps.core.actors import actor_for
from apps.core.exceptions import DomainError
from apps.portal.tests.test_review_page import ReviewTestBase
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
