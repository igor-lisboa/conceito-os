"""The client's approval progress on the portal post refreshes by polling (DLV-046, POR-026).

The polled fragment is read-only: the decision form stays on the page, outside the polled part.
"""

from django.test import override_settings
from django.urls import reverse

from apps.accounts.roles import Role
from apps.core.actors import actor_for
from apps.core.testing import make_membership, make_organization
from apps.production.tests.test_approval_progress import ApprovalProgressTestCase


class PortalApprovalProgressPollTests(ApprovalProgressTestCase):
    def progress_url(self):
        return reverse("portal_approval_progress", args=[self.piece])

    def test_the_portal_post_polls_the_progress_and_not_the_decision_form(self):
        self.client.force_login(self.people[0].user)
        response = self.client.get(reverse("portal_detail", args=[self.piece]))

        self.assertContains(response, f'data-poll-url="{self.progress_url()}"')
        html = response.content.decode()
        polled = html[html.index("data-poll-url"):]
        polled = polled[: polled.index("</div>")]
        self.assertNotIn("decision", polled)
        self.assertNotIn("csrfmiddlewaretoken", polled)

    def test_the_fragment_shows_the_progress_and_no_form(self):
        self.client.force_login(self.people[0].user)

        response = self.client.get(self.progress_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "approvals so far for this version.")
        self.assertNotContains(response, "<form")
        self.assertNotContains(response, "<html")

    def test_a_decision_by_another_client_person_shows_up_on_the_next_poll(self):
        self.set_rule("minimum", minimum=2)
        self.client.force_login(self.people[1].user)
        before = self.client.get(self.progress_url()).content.decode()

        self.service.decide_client(actor_for(self.people[0]), self.piece, approve=True)

        after = self.client.get(self.progress_url()).content.decode()
        self.assertIn("0 of 2 approvals", before)
        self.assertIn("1 of 2 approvals", after)

    def test_the_fragment_is_empty_once_the_post_is_no_longer_waiting_for_the_client(self):
        self.client.force_login(self.people[0].user)
        self.service.decide_client(actor_for(self.people[0]), self.piece, approve=True)

        response = self.client.get(self.progress_url())

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "approvals so far")

    def test_another_clients_person_cannot_poll_this_post(self):
        other_client = make_membership(self.agency, Role.CLIENT, username="outra-marca")
        self.client.force_login(other_client.user)

        self.assertEqual(self.client.get(self.progress_url()).status_code, 404)

    def test_a_client_person_of_another_organization_cannot_poll_the_post(self):
        other = make_membership(make_organization("Outra agência"), Role.CLIENT, username="outra-agencia")
        self.client.force_login(other.user)

        self.assertEqual(self.client.get(self.progress_url()).status_code, 404)

    def test_the_fragment_needs_a_login(self):
        self.assertEqual(self.client.get(self.progress_url()).status_code, 302)

    @override_settings(REALTIME_POLL_SECONDS=0)
    def test_zero_seconds_still_renders_the_progress(self):
        self.client.force_login(self.people[0].user)

        response = self.client.get(reverse("portal_detail", args=[self.piece]))

        self.assertContains(response, 'data-poll-seconds="0"')
        self.assertContains(response, "approvals so far for this version.")
