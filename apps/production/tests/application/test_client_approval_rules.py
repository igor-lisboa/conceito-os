"""Sending to the client needs someone who can approve (PRO-022), and partial approvals tell the rest (3B).

Maps to specs/modules/production-approval.md (PRO-022) and specs/modules/notifications.md.
"""

from unittest import TestCase

from apps.accounts.roles import Role
from apps.core.exceptions import DomainError
from apps.production.domain.content import CLIENT_APPROVAL_ALL, ClientApprovalPolicy
from apps.production.domain.states import ContentState

from .fakes import Harness, actor

PERSON_A = 20
PERSON_B = 21
PERSON_C = 22


class SendingToClientTests(TestCase):
    def setUp(self):
        self.h = Harness()
        self.owner = self.h.owner()
        self.creative = actor(Role.CREATIVE, 3, client_ids={Harness.CLIENT_ID})
        self.content_id = self.h.create(self.creative)
        self.key = (Harness.ORGANIZATION_ID, Harness.CLIENT_ID)

    def _to_internal_review(self):
        self.h.service.move_to(self.creative, self.content_id, ContentState.PLANNED)
        self.h.service.move_to(self.creative, self.content_id, ContentState.IN_PRODUCTION)
        self.h.service.move_to(self.creative, self.content_id, ContentState.INTERNAL_REVIEW)

    def test_nobody_on_the_client_side_blocks_sending_to_client_review(self):
        self.h.repository.policies = {self.key: ClientApprovalPolicy(contacts=0)}
        self._to_internal_review()

        with self.assertRaises(DomainError) as raised:
            self.h.service.decide_internal(self.owner, self.content_id, approve=True)
        self.assertIn("Add at least one person who can approve", str(raised.exception))

        stored = self.h.repository.get(Harness.ORGANIZATION_ID, self.content_id)
        self.assertEqual(stored.state, ContentState.INTERNAL_REVIEW)

    def test_one_person_on_the_client_side_lets_it_go_to_client_review(self):
        self.h.repository.policies = {self.key: ClientApprovalPolicy(contacts=1)}
        self._to_internal_review()

        self.h.service.decide_internal(self.owner, self.content_id, approve=True)

        stored = self.h.repository.get(Harness.ORGANIZATION_ID, self.content_id)
        self.assertEqual(stored.state, ContentState.CLIENT_REVIEW)


# NTF-011: while more client approvals are needed, each person who has not approved is told the count;
# each new count is one message, and the people who approved are not told.
class ClientProgressNotificationTests(TestCase):
    def setUp(self):
        self.h = Harness()
        self.owner = self.h.owner()
        self.creative = actor(Role.CREATIVE, 3, client_ids={Harness.CLIENT_ID})
        self.content_id = self.h.create(self.creative)
        self.key = (Harness.ORGANIZATION_ID, Harness.CLIENT_ID)
        self.h.repository.policies = {self.key: ClientApprovalPolicy(mode=CLIENT_APPROVAL_ALL, contacts=3)}
        self.h.service.move_to(self.creative, self.content_id, ContentState.PLANNED)
        self.h.service.move_to(self.creative, self.content_id, ContentState.IN_PRODUCTION)
        self.h.service.move_to(self.creative, self.content_id, ContentState.INTERNAL_REVIEW)
        self.h.service.decide_internal(self.owner, self.content_id, approve=True)
        self.h.notifier.calls.clear()

    def _approve(self, user_id):
        person = actor(Role.CLIENT, user_id, client_ids={Harness.CLIENT_ID})
        self.h.service.decide_client(person, self.content_id, approve=True)

    def test_a_partial_approval_tells_the_people_who_have_not_approved(self):
        self._approve(PERSON_A)

        call = self.h.notifier.calls[-1]
        self.assertEqual(call["kind"], "client_approval_progress")
        self.assertEqual(call["exclude_user_ids"], [PERSON_A])

    def test_each_new_count_is_a_new_message_so_nobody_gets_the_same_count_twice(self):
        self._approve(PERSON_A)
        self._approve(PERSON_B)

        keys = [c["event_key"] for c in self.h.notifier.calls if c["kind"] == "client_approval_progress"]
        self.assertEqual(len(keys), 2)
        self.assertEqual(len(set(keys)), 2)

    def test_the_last_approval_approves_the_piece_and_sends_no_progress_message(self):
        self._approve(PERSON_A)
        self._approve(PERSON_B)
        self.h.notifier.calls.clear()

        self._approve(PERSON_C)

        self.assertEqual(self.h.notifier.kinds(), ["approved_by_client"])
