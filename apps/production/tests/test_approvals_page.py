"""The team approvals screen (SCR-046, PRO-054, PRO-055; DLV-048) and the birthday in chat (DLV-017).

Columns Aprovação, Ajuste and Aprovado; filters by client, month and status; the links panel for people who
may manage links. A client never opens the screen, and no one sees a client they cannot see (SEC-017).
"""

from django.urls import reverse
from django.utils import timezone

from apps.core.actors import actor_for
from apps.portal import links, review
from apps.portal.tests.test_review_page import ReviewTestBase
from apps.production.comments import add_chat_message


class ApprovalsScreenTests(ReviewTestBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.owner.user)
        self.url = reverse("team_approvals")

    def test_the_screen_shows_the_waiting_posts_in_the_waiting_column(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Pão de queijo")
        self.assertContains(response, "Clareamento")
        self.assertContains(response, "No approved post yet.")

    def test_a_client_cannot_open_the_screen(self):
        self.client.force_login(self.person.user)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_the_client_filter_hides_other_clients_posts(self):
        response = self.client.get(self.url, {"client": self.bakery.pk})
        self.assertContains(response, "Pão de queijo")
        self.assertNotContains(response, "Clareamento")

    def test_an_adjustment_shows_its_message_and_the_status_filter_finds_it(self):
        review.decide(actor_for(self.person), self.bakery_piece.pk, approve=False, comment="Trocar a foto da capa",
                      author=self.person.user)
        response = self.client.get(self.url)
        self.assertContains(response, "Adjustment requested:")
        self.assertContains(response, "Trocar a foto da capa")

        only_adjusted = self.client.get(self.url, {"status": "adjustment"})
        self.assertContains(only_adjusted, "Pão de queijo")
        self.assertNotContains(only_adjusted, "Clareamento")

    def test_an_invalid_month_is_a_recoverable_error(self):
        response = self.client.get(self.url, {"month": "2026-13"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Enter a month as YYYY-MM.")

    def test_a_month_without_posts_shows_no_post(self):
        response = self.client.get(self.url, {"month": "2001-01"})
        self.assertNotContains(response, "Pão de queijo")

    def test_the_list_view_shows_the_status_of_each_post(self):
        response = self.client.get(self.url, {"view": "list"})
        self.assertContains(response, "<table")
        self.assertContains(response, "Waiting for the client")

    def test_clear_filters_shows_only_when_a_filter_is_set(self):
        self.assertNotContains(self.client.get(self.url), "Clear filters")
        self.assertContains(self.client.get(self.url, {"status": "approved"}), "Clear filters")

    def test_the_links_panel_copies_the_active_link_and_says_no_link_otherwise(self):
        link = links.create_link(self.owner, self.bakery)
        response = self.client.get(self.url)
        self.assertContains(response, "Links for clients")
        self.assertContains(response, links.link_url(link, response.wsgi_request))  # D-155: the request host
        self.assertContains(response, "Copy link")
        self.assertContains(response, "No link")

    def test_a_creative_sees_the_screen_but_no_links_panel(self):
        from apps.accounts.roles import Role
        from apps.core.testing import make_membership

        creative = make_membership(self.agency, Role.CREATIVE, username="criativa")
        links.create_link(self.owner, self.bakery)
        self.client.force_login(creative.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Links for clients")
        self.assertNotContains(response, "/review/")


class BirthdayInChatTests(ReviewTestBase):
    def test_a_team_birthday_marker_shows_to_the_team_and_never_to_the_client(self):
        today = timezone.localdate()
        self.owner.birthday_day = today.day
        self.owner.birthday_month = today.month
        self.owner.save(update_fields=["birthday_day", "birthday_month"])
        add_chat_message(self.bakery_piece, "parabéns-no-chat", author=self.owner.user)

        self.client.force_login(self.owner.user)
        team = self.client.get(reverse("content_chat_thread", args=[self.bakery_piece.pk]))
        self.assertContains(team, "birthday-marker")

        self.client.force_login(self.person.user)
        portal = self.client.get(reverse("portal_chat_thread", args=[self.bakery_piece.pk]))
        self.assertContains(portal, "parabéns-no-chat")
        self.assertNotContains(portal, "birthday-marker")
