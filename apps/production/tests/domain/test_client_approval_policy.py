"""The client's approval rule: any one person, every person with access, or a set minimum.

Maps to specs/modules/production-approval.md (PRO-007) and specs/modules/clients-briefing.md (CLI-010).
"""

from unittest import TestCase

from apps.core.exceptions import DomainError
from apps.production.domain.content import (
    CLIENT_APPROVAL_ALL,
    CLIENT_APPROVAL_ANY,
    CLIENT_APPROVAL_MINIMUM,
    ClientApprovalPolicy,
)
from apps.production.domain.states import ContentState
from apps.production.tests.domain.test_content import REVIEWER, move_to_internal_review, new_content

PEOPLE = [201, 202, 203]


def in_client_review():
    content = new_content()
    move_to_internal_review(content)
    content.decide_internal(approve=True, comment="", actor_user_id=REVIEWER)
    return content


class ApprovalsNeededTests(TestCase):
    def test_any_needs_one_person_whatever_the_contacts(self):
        self.assertEqual(ClientApprovalPolicy(mode=CLIENT_APPROVAL_ANY, contacts=4).approvals_needed(), 1)

    def test_all_needs_every_contact(self):
        self.assertEqual(ClientApprovalPolicy(mode=CLIENT_APPROVAL_ALL, contacts=3).approvals_needed(), 3)

    def test_all_with_no_contacts_still_needs_one(self):
        self.assertEqual(ClientApprovalPolicy(mode=CLIENT_APPROVAL_ALL, contacts=0).approvals_needed(), 1)

    def test_minimum_uses_the_set_number(self):
        policy = ClientApprovalPolicy(mode=CLIENT_APPROVAL_MINIMUM, minimum=2, contacts=5)
        self.assertEqual(policy.approvals_needed(), 2)

    def test_minimum_never_asks_for_more_people_than_exist(self):
        policy = ClientApprovalPolicy(mode=CLIENT_APPROVAL_MINIMUM, minimum=5, contacts=2)
        self.assertEqual(policy.approvals_needed(), 2)


class DecisionUnderPolicyTests(TestCase):
    def test_any_one_approval_approves_the_piece(self):
        content = in_client_review()
        policy = ClientApprovalPolicy(contacts=3)
        content.decide_client(approve=True, comment="", actor_user_id=PEOPLE[0], policy=policy)
        self.assertEqual(content.state, ContentState.APPROVED)

    def test_all_waits_until_every_person_approved(self):
        content = in_client_review()
        policy = ClientApprovalPolicy(mode=CLIENT_APPROVAL_ALL, contacts=3)

        content.decide_client(approve=True, comment="", actor_user_id=PEOPLE[0], policy=policy)
        content.decide_client(approve=True, comment="", actor_user_id=PEOPLE[1], policy=policy)
        self.assertEqual(content.state, ContentState.CLIENT_REVIEW)

        content.decide_client(approve=True, comment="", actor_user_id=PEOPLE[2], policy=policy)
        self.assertEqual(content.state, ContentState.APPROVED)

    def test_minimum_approves_at_the_set_number(self):
        content = in_client_review()
        policy = ClientApprovalPolicy(mode=CLIENT_APPROVAL_MINIMUM, minimum=2, contacts=3)

        content.decide_client(approve=True, comment="", actor_user_id=PEOPLE[0], policy=policy)
        self.assertEqual(content.state, ContentState.CLIENT_REVIEW)
        content.decide_client(approve=True, comment="", actor_user_id=PEOPLE[1], policy=policy)
        self.assertEqual(content.state, ContentState.APPROVED)

    def test_partial_approval_is_recorded_as_an_event_with_counts(self):
        content = in_client_review()
        policy = ClientApprovalPolicy(mode=CLIENT_APPROVAL_ALL, contacts=2)

        content.decide_client(approve=True, comment="", actor_user_id=PEOPLE[0], policy=policy)

        events = [e for e in content.pull_events() if e.name == "content.client_approval_recorded"]
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].data, {"version": 1, "approvals": 1, "needed": 2})

    def test_the_same_person_cannot_approve_twice(self):
        content = in_client_review()
        policy = ClientApprovalPolicy(mode=CLIENT_APPROVAL_ALL, contacts=2)
        content.decide_client(approve=True, comment="", actor_user_id=PEOPLE[0], policy=policy)

        with self.assertRaises(DomainError) as raised:
            content.decide_client(approve=True, comment="", actor_user_id=PEOPLE[0], policy=policy)
        self.assertEqual(str(raised.exception), "You already approved this version.")
        self.assertEqual(content.state, ContentState.CLIENT_REVIEW)

    def test_a_request_for_changes_from_one_person_sends_it_back(self):
        content = in_client_review()
        policy = ClientApprovalPolicy(mode=CLIENT_APPROVAL_ALL, contacts=3)
        content.decide_client(approve=True, comment="", actor_user_id=PEOPLE[0], policy=policy)

        content.decide_client(approve=False, comment="Troque a foto", actor_user_id=PEOPLE[1], policy=policy)

        self.assertEqual(content.state, ContentState.CHANGES_REQUESTED)

    def test_approvals_on_an_older_version_do_not_count(self):
        content = in_client_review()
        policy = ClientApprovalPolicy(mode=CLIENT_APPROVAL_ALL, contacts=2)
        content.decide_client(approve=True, comment="", actor_user_id=PEOPLE[0], policy=policy)
        self.assertEqual(content.client_approvers(), {PEOPLE[0]})


class InternalApprovalNeedsAContactTests(TestCase):
    def test_sending_to_client_review_with_nobody_who_can_approve_is_refused(self):
        content = move_to_internal_review_content()
        with self.assertRaises(DomainError):
            content.decide_internal(
                approve=True, comment="", actor_user_id=REVIEWER, policy=ClientApprovalPolicy(contacts=0)
            )
        self.assertEqual(content.state, ContentState.INTERNAL_REVIEW)

    def test_with_one_contact_it_goes_to_client_review(self):
        content = move_to_internal_review_content()
        content.decide_internal(
            approve=True, comment="", actor_user_id=REVIEWER, policy=ClientApprovalPolicy(contacts=1)
        )
        self.assertEqual(content.state, ContentState.CLIENT_REVIEW)

    def test_without_a_policy_the_check_is_not_applied(self):
        content = move_to_internal_review_content()
        content.decide_internal(approve=True, comment="", actor_user_id=REVIEWER)
        self.assertEqual(content.state, ContentState.CLIENT_REVIEW)


def move_to_internal_review_content():
    content = new_content()
    move_to_internal_review(content)
    return content
