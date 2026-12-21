"""The approval progress on the team's piece page refreshes by polling (DLV-046, PRO-044, PRO-045).

The polled part is read-only; the manual-approval form stays out of it, so a typed reason is never replaced.
"""

from django.test import override_settings
from django.urls import reverse

from apps.accounts.roles import Role
from apps.core.actors import actor_for
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.tests.test_approval_progress import ApprovalProgressTestCase


class ApprovalProgressPollTests(ApprovalProgressTestCase):
    def progress_url(self):
        return reverse("content_approval_progress", args=[self.piece])

    def test_the_piece_page_polls_the_progress_and_not_the_form(self):
        self.client.force_login(self.owner.user)
        response = self.client.get(reverse("content_detail", args=[self.piece]))

        self.assertContains(response, f'data-poll-url="{self.progress_url()}"')
        html = response.content.decode()
        polled = html[html.index("data-poll-url"):]
        polled = polled[: polled.index("</div>")]
        self.assertNotIn("manual-reason", polled)
        self.assertNotIn("csrfmiddlewaretoken", polled)

    def test_the_fragment_shows_the_progress_and_no_form(self):
        self.client.force_login(self.owner.user)

        response = self.client.get(self.progress_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Client approvals: 0 of 1 so far for this version.")
        self.assertNotContains(response, "manual-reason")
        self.assertNotContains(response, "<html")

    def test_a_client_approval_shows_up_on_the_next_poll_without_a_reload(self):
        self.client.force_login(self.owner.user)
        before = self.client.get(self.progress_url()).content.decode()

        self.service.decide_client(actor_for(self.people[0]), self.piece, approve=True)

        after = self.client.get(self.progress_url())
        self.assertIn("Client approvals: 0 of 1", before)
        self.assertNotContains(after, "Client approvals: 0 of 1")
        self.assertContains(after, "Approved by")

    def test_another_organization_cannot_poll_the_piece(self):
        other = make_owner(make_organization("Outra agência"))
        self.client.force_login(other.user)

        self.assertEqual(self.client.get(self.progress_url()).status_code, 404)

    def test_a_client_person_cannot_poll_the_team_progress(self):
        self.client.force_login(self.people[0].user)

        self.assertIn(self.client.get(self.progress_url()).status_code, (403, 404))

    def test_a_creative_outside_the_client_cannot_poll_the_piece(self):
        outsider = make_membership(self.agency, Role.CREATIVE, username="fora-do-cliente")
        self.client.force_login(outsider.user)

        self.assertEqual(self.client.get(self.progress_url()).status_code, 404)

    def test_the_fragment_needs_a_login(self):
        self.assertEqual(self.client.get(self.progress_url()).status_code, 302)

    @override_settings(REALTIME_POLL_SECONDS=0)
    def test_zero_seconds_still_renders_the_progress_without_polling(self):
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("content_detail", args=[self.piece]))

        self.assertContains(response, 'data-poll-seconds="0"')
        self.assertContains(response, "Client approvals: 0 of 1")
