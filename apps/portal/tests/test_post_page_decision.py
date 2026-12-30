"""The post page takes the same decision as the review page, and says where the post is (POR-013, POR-028, UXC-30)."""

from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import ClientAccess
from apps.core.testing import make_membership
from apps.portal import links
from apps.portal.tests.test_review_page import ReviewTestBase
from apps.production.domain.states import ContentState


class PostPageDecisionTests(ReviewTestBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.person.user)
        self.page = reverse("portal_detail", args=[self.bakery_piece.pk])

    def test_it_has_the_two_buttons_that_ask_first(self):
        response = self.client.get(self.page)

        self.assertContains(response, 'data-confirm="Approve this post?"')
        self.assertContains(response, 'value="request_changes"')
        self.assertContains(response, "Waiting for your approval")

    def test_a_refused_decision_keeps_what_was_typed(self):
        response = self.client.post(self.page, {"decision": "", "comment": "Trocar a foto"})

        self.assertContains(response, "Trocar a foto", status_code=400)
        self.assertContains(response, "Choose approve or request changes.", status_code=400)

    def test_after_approving_it_shows_the_state_and_the_undo(self):
        response = self.client.post(self.page, {"decision": "approve"}, follow=True)

        self.assertEqual(self.state_of(self.bakery_piece), ContentState.APPROVED)
        self.assertContains(response, "Undo my approval")
        self.assertNotContains(response, 'value="approve"')

    def test_the_first_of_two_people_reads_that_they_already_approved(self):
        second = make_membership(self.agency, Role.CLIENT, username="segunda-pessoa")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=second)
        self.bakery.approval_mode, self.bakery.approval_minimum = "minimum", 2
        self.bakery.approval_without_login = False
        self.bakery.save()

        self.client.post(self.page, {"decision": "approve"})

        self.assertEqual(self.state_of(self.bakery_piece), ContentState.CLIENT_REVIEW)
        for page in (self.page, reverse("portal_list")):
            response = self.client.get(page)
            self.assertContains(response, "You already approved this version.")
            self.assertContains(response, "Undo my approval")
            self.assertNotContains(response, 'value="approve"')


class LinkPageTests(ReviewTestBase):
    def test_the_link_page_asks_for_the_name_and_shows_no_marketing(self):
        link = links.create_link(self.owner, self.bakery)

        response = self.client.get(reverse("approval_link_page", args=[link.token]))

        self.assertNotContains(response, "formnovalidate")
        self.assertNotContains(response, "How it works")
        self.assertNotContains(response, reverse("login"))
