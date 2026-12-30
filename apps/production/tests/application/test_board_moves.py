"""Board drops (DLV-034, PRO-034 to PRO-042), tested with in-memory fakes.

Each test is one rule a person can run into on the board: who may drop where, which drops ask for what,
and what each drop does to the piece and its log.
"""

import uuid
from datetime import timedelta
from unittest import TestCase

from apps.accounts.roles import Role
from apps.core.exceptions import DomainError, Forbidden
from apps.production.domain.board import ColumnKind, ColumnRef
from apps.production.domain.content import ApprovalDecision, ApprovalMethod, ClientApprovalPolicy, ConfirmationRequired
from apps.production.domain.states import ContentState

from .fakes import NOW, Harness, actor

ORG = Harness.ORGANIZATION_ID
CLIENT = Harness.CLIENT_ID
TEAM_MEMBER = 2
CLIENT_PERSON_A = 7
CLIENT_PERSON_B = 8


def board(harness):
    """One column per kind, as the standard board has them; returns {kind: ColumnRef}."""
    columns = {}
    for kind in ColumnKind:
        ref = ColumnRef(id=uuid.uuid4(), name=kind.label, kind=kind)
        harness.repository.columns[(ORG, ref.id)] = ref
        columns[kind] = ref
    return columns


class BoardMoveTestCase(TestCase):
    def setUp(self):
        self.h = Harness()
        self.owner = self.h.owner()
        self.creative = actor(Role.CREATIVE, TEAM_MEMBER, client_ids=(CLIENT,))
        self.columns = board(self.h)
        self.h.repository.client_people_ids = [(ORG, CLIENT_PERSON_A), (ORG, CLIENT_PERSON_B)]

    def drop(self, actor_, content, kind, **fields):
        return self.h.service.move_card(actor_, content, column_id=self.columns[kind].id, **fields)

    def approved_piece(self, *, client_approval=True):
        """A piece the owner has moved to Approved by hand (with a client approval when the client needs one)."""
        self.h.repository.client_rules[(ORG, CLIENT)] = client_approval
        piece = self.h.create(self.owner)
        if client_approval:
            self.drop(self.owner, piece, ColumnKind.APPROVED, reason="Approved on WhatsApp",
                      approver_ids=[CLIENT_PERSON_A])
        else:
            self.drop(self.owner, piece, ColumnKind.APPROVED, reason="Approved internally")
        return piece

    def state_of(self, piece):
        return self.h.repository.rows[piece].state


# PRM-014: creatives move cards between work columns and back from Ajuste; the server refuses any other move.
class WhoMayDropWhereTests(BoardMoveTestCase):
    # EVT-006
    def test_a_creative_moves_a_card_between_work_columns_and_the_move_is_logged(self):
        """PRO-037: a board move is logged as content.moved with the columns and the person."""
        piece = self.h.create(self.owner)

        moved = self.drop(self.creative, piece, ColumnKind.WORK)

        self.assertEqual(moved.column_id, self.columns[ColumnKind.WORK].id)
        self.assertEqual(self.state_of(piece), ContentState.DRAFT)  # work to work keeps the state
        event = [e for e in self.h.audit.events if e["action"] == "content.moved"][-1]
        self.assertEqual(event["metadata"]["from_column"], "Unset")
        self.assertEqual(event["metadata"]["to_column"], ColumnKind.WORK.label)
        self.assertEqual(event["actor_user_id"], TEAM_MEMBER)

    def test_a_creative_cannot_drop_a_card_into_client_approval(self):
        piece = self.h.create(self.owner)

        with self.assertRaises(Forbidden):
            self.drop(self.creative, piece, ColumnKind.CLIENT_APPROVAL)

    def test_a_creative_moves_a_card_from_adjustment_back_to_work(self):
        piece = self.h.create(self.owner)
        self.drop(self.owner, piece, ColumnKind.ADJUSTMENT, reason="Change the headline")

        self.drop(self.creative, piece, ColumnKind.WORK)

        self.assertEqual(self.state_of(piece), ContentState.IN_PRODUCTION)

    def test_a_creative_cannot_drop_an_approved_card_back_to_work(self):
        piece = self.approved_piece()

        with self.assertRaises(Forbidden):
            self.drop(self.creative, piece, ColumnKind.WORK, confirmed=True)

    def test_a_drop_into_the_same_column_changes_nothing(self):
        piece = self.h.create(self.owner)
        self.drop(self.owner, piece, ColumnKind.WORK)
        events = len(self.h.audit.events)

        self.drop(self.owner, piece, ColumnKind.WORK)

        self.assertEqual(len(self.h.audit.events), events)

    def test_a_drop_into_an_unknown_or_archived_column_is_refused(self):
        piece = self.h.create(self.owner)
        archived = ColumnRef(id=uuid.uuid4(), name="Old", kind=ColumnKind.WORK, archived=True)
        self.h.repository.columns[(ORG, archived.id)] = archived

        with self.assertRaises(DomainError):
            self.h.service.move_card(self.owner, piece, column_id=archived.id)
        with self.assertRaises(DomainError):
            self.h.service.move_card(self.owner, piece, column_id=uuid.uuid4())


class ReasonsAndDatesTests(BoardMoveTestCase):
    # PRO-036
    def test_a_drop_into_adjustment_needs_a_reason(self):
        piece = self.h.create(self.owner)

        with self.assertRaises(DomainError):
            self.drop(self.owner, piece, ColumnKind.ADJUSTMENT, reason="  ")

        self.assertEqual(self.state_of(piece), ContentState.DRAFT)

    def test_a_drop_into_approved_needs_a_reason(self):
        self.h.repository.client_rules[(ORG, CLIENT)] = False
        piece = self.h.create(self.owner)

        with self.assertRaises(DomainError):
            self.drop(self.owner, piece, ColumnKind.APPROVED, reason="")

    def test_a_drop_into_scheduled_needs_a_date_in_the_future(self):
        piece = self.approved_piece(client_approval=False)

        with self.assertRaises(DomainError):
            self.drop(self.owner, piece, ColumnKind.SCHEDULED, when=NOW - timedelta(days=1))
        with self.assertRaises(DomainError):
            self.drop(self.owner, piece, ColumnKind.SCHEDULED, when=None)

        self.drop(self.owner, piece, ColumnKind.SCHEDULED, when=NOW + timedelta(days=3))
        self.assertEqual(self.state_of(piece), ContentState.SCHEDULED)

    def test_a_drop_into_published_needs_the_link(self):
        piece = self.approved_piece(client_approval=False)

        with self.assertRaises(DomainError):
            self.drop(self.owner, piece, ColumnKind.PUBLISHED, link="")

        self.drop(self.owner, piece, ColumnKind.PUBLISHED, link="https://example.com/post")
        self.assertEqual(self.state_of(piece), ContentState.PUBLISHED)


class ClientApprovalDropTests(BoardMoveTestCase):
    def test_a_drop_into_client_approval_records_the_internal_approval_and_waits_for_the_client(self):
        piece = self.h.create(self.owner)

        self.drop(self.owner, piece, ColumnKind.CLIENT_APPROVAL)

        self.assertEqual(self.state_of(piece), ContentState.CLIENT_REVIEW)
        self.assertEqual(self.h.repository.rows[piece].approvals[-1].stage.value, "internal")

    def test_a_drop_into_client_approval_is_refused_when_the_client_does_not_need_approval(self):
        self.h.repository.client_rules[(ORG, CLIENT)] = False
        piece = self.h.create(self.owner)

        with self.assertRaises(DomainError):
            self.drop(self.owner, piece, ColumnKind.CLIENT_APPROVAL)

    def test_approving_by_hand_records_the_client_person_as_manual_and_the_team_member_who_recorded_it(self):
        piece = self.approved_piece()

        approval = [a for a in self.h.repository.rows[piece].approvals if a.stage.value == "client"][-1]
        self.assertEqual(self.state_of(piece), ContentState.APPROVED)
        self.assertEqual(approval.method, ApprovalMethod.MANUAL.value)
        self.assertEqual(approval.actor_user_id, CLIENT_PERSON_A)
        self.assertEqual(approval.recorded_by_user_id, self.owner.user_id)
        self.assertEqual(approval.decision, ApprovalDecision.APPROVED)

    def test_with_two_people_needed_one_approval_leaves_the_piece_waiting_for_the_other(self):
        self.h.repository.policies = {(ORG, CLIENT): ClientApprovalPolicy(mode="all", contacts=2)}
        piece = self.h.create(self.owner)

        self.drop(self.owner, piece, ColumnKind.APPROVED, reason="Approved on WhatsApp",
                  approver_ids=[CLIENT_PERSON_A])

        self.assertEqual(self.state_of(piece), ContentState.CLIENT_REVIEW)
        self.assertEqual(self.h.repository.rows[piece].client_approvers(), {CLIENT_PERSON_A})
        # It stays out of Aprovado until the rule is met: its column follows the state.
        self.assertNotEqual(self.h.repository.rows[piece].column_id, self.columns[ColumnKind.APPROVED].id)

    def test_a_drop_into_approved_needs_at_least_one_client_person(self):
        piece = self.h.create(self.owner)

        with self.assertRaises(DomainError):
            self.drop(self.owner, piece, ColumnKind.APPROVED, reason="Approved", approver_ids=[])

    def test_an_approver_must_be_a_person_of_this_client(self):
        piece = self.h.create(self.owner)

        with self.assertRaises(DomainError):
            self.drop(self.owner, piece, ColumnKind.APPROVED, reason="Approved", approver_ids=[999])

    def test_the_same_person_cannot_approve_twice(self):
        self.h.repository.policies = {(ORG, CLIENT): ClientApprovalPolicy(mode="all", contacts=2)}
        piece = self.h.create(self.owner)
        self.drop(self.owner, piece, ColumnKind.APPROVED, reason="Approved", approver_ids=[CLIENT_PERSON_A])

        with self.assertRaises(DomainError):
            self.drop(self.owner, piece, ColumnKind.APPROVED, reason="Approved", approver_ids=[CLIENT_PERSON_A])


class ApprovedCardTests(BoardMoveTestCase):
    def test_taking_an_approved_card_back_to_work_asks_for_confirmation_then_removes_the_approval(self):
        piece = self.approved_piece()

        with self.assertRaises(ConfirmationRequired):
            self.drop(self.owner, piece, ColumnKind.WORK)
        self.assertEqual(self.state_of(piece), ContentState.APPROVED)

        self.drop(self.owner, piece, ColumnKind.WORK, confirmed=True)

        self.assertEqual(self.state_of(piece), ContentState.IN_PRODUCTION)
        self.assertEqual(self.h.repository.rows[piece].approvals[-1].decision, ApprovalDecision.APPROVAL_REMOVED)

    def test_a_scheduled_card_is_unscheduled_first_when_it_goes_back_to_work(self):
        piece = self.approved_piece(client_approval=False)
        self.drop(self.owner, piece, ColumnKind.SCHEDULED, when=NOW + timedelta(days=3))

        self.drop(self.owner, piece, ColumnKind.WORK)

        self.assertEqual(self.state_of(piece), ContentState.IN_PRODUCTION)

    def test_an_approved_card_moved_to_adjustment_records_the_client_request_for_changes(self):
        piece = self.approved_piece()

        with self.assertRaises(ConfirmationRequired):
            self.drop(self.owner, piece, ColumnKind.ADJUSTMENT, reason="The price is wrong")
        self.drop(self.owner, piece, ColumnKind.ADJUSTMENT, reason="The price is wrong", confirmed=True)

        self.assertEqual(self.state_of(piece), ContentState.CHANGES_REQUESTED)
        decisions = [a.decision for a in self.h.repository.rows[piece].approvals]
        self.assertIn(ApprovalDecision.CHANGES_REQUESTED, decisions)
        self.assertEqual(decisions[-1], ApprovalDecision.CHANGES_REQUESTED)


class PublishedAndFailedTests(BoardMoveTestCase):
    def test_a_published_card_only_goes_back_to_approved_with_a_reason(self):
        piece = self.approved_piece(client_approval=False)
        self.drop(self.owner, piece, ColumnKind.PUBLISHED, link="https://example.com/post")

        with self.assertRaises(DomainError):
            self.drop(self.owner, piece, ColumnKind.WORK)
        with self.assertRaises(DomainError):
            self.drop(self.owner, piece, ColumnKind.APPROVED, reason="")

        self.drop(self.owner, piece, ColumnKind.APPROVED, reason="Recorded by mistake")
        self.assertEqual(self.state_of(piece), ContentState.APPROVED)

    def test_a_failed_publication_can_be_published_by_hand_with_the_link(self):
        piece = self.approved_piece(client_approval=False)
        self.drop(self.owner, piece, ColumnKind.SCHEDULED, when=NOW + timedelta(days=3))
        self.h.service.mark_failed(self.owner, piece, reason="The network refused the post")
        self.assertEqual(self.state_of(piece), ContentState.FAILED)

        self.drop(self.owner, piece, ColumnKind.PUBLISHED, link="https://example.com/post")

        self.assertEqual(self.state_of(piece), ContentState.PUBLISHED)

    def test_a_creative_cannot_schedule_a_card_even_when_it_is_approved(self):
        piece = self.approved_piece(client_approval=False)

        with self.assertRaises(Forbidden):
            self.drop(self.creative, piece, ColumnKind.SCHEDULED, when=NOW + timedelta(days=3))
