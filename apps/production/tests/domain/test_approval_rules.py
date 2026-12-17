"""The client's approval rule: how many people must approve (PRO-007, PRO-022, CLI-010, DLV-035)."""

from django.test import SimpleTestCase

from apps.production.domain.content import (
    CLIENT_APPROVAL_ALL,
    CLIENT_APPROVAL_ANY,
    CLIENT_APPROVAL_MINIMUM,
    ClientApprovalPolicy,
)


class ApprovalRuleTests(SimpleTestCase):
    def test_any_one_person_is_enough_whatever_the_number_of_people(self):
        self.assertEqual(ClientApprovalPolicy(mode=CLIENT_APPROVAL_ANY, contacts=4).approvals_needed(), 1)

    def test_all_needs_every_person_with_access(self):
        self.assertEqual(ClientApprovalPolicy(mode=CLIENT_APPROVAL_ALL, contacts=3).approvals_needed(), 3)

    def test_minimum_needs_the_number_asked_for(self):
        self.assertEqual(
            ClientApprovalPolicy(mode=CLIENT_APPROVAL_MINIMUM, minimum=2, contacts=3).approvals_needed(), 2
        )

    def test_minimum_never_asks_for_more_people_than_exist(self):
        self.assertEqual(
            ClientApprovalPolicy(mode=CLIENT_APPROVAL_MINIMUM, minimum=5, contacts=3).approvals_needed(), 3
        )

    def test_one_approval_is_always_needed_even_with_nobody_listed(self):
        self.assertEqual(ClientApprovalPolicy(mode=CLIENT_APPROVAL_ALL, contacts=0).approvals_needed(), 1)
        self.assertEqual(
            ClientApprovalPolicy(mode=CLIENT_APPROVAL_MINIMUM, minimum=2, contacts=0).approvals_needed(), 1
        )
