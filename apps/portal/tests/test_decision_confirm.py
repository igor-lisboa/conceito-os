"""Approve and request-changes ask for confirmation first (UXC-30, D-126).

The confirmation is on the buttons in the page; the server still records only what is posted. The undo
the decision also describes is not built yet (see the spec and the handoff note).
"""

from django.urls import reverse

from apps.portal.tests import test_review_page as review


class DecisionConfirmTests(review.ReviewTestBase):
    def test_the_approve_button_asks_before_recording_the_decision(self):
        self.client.force_login(self.person.user)

        response = self.client.get(reverse("portal_list"))

        self.assertContains(response, 'data-confirm="Approve this post?"')

    def test_request_changes_asks_before_sending_the_post_back(self):
        self.client.force_login(self.person.user)

        response = self.client.get(reverse("portal_list"))

        self.assertContains(response, "Ask for changes to this post? The team will see your message.")
