"""The review page and decisions through the approval link (DLV-042, DLV-043, POR-012 to POR-018, POR-023, POR-028).

Signed-in client people and link visitors see the same page, limited to one client. A link decision needs the
typed name and records the evidence of the visit (POR-017). One link approval approves the post (POR-015).
"""

import re
from unittest import mock

from django.test import Client as HttpClient
from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.actors import actor_for
from apps.core.testing import add_client_contact, make_membership, make_organization, make_owner
from apps.portal import link_views, links
from apps.production.composition import build_content_service
from apps.production.domain.content import ApprovalMethod, ContentFormat, VersionData
from apps.production.domain.states import ContentState
from apps.production.models import Approval, ContentItem
from apps.production.tests.post_data import PLANNED_FOR

UA = "Mozilla/5.0 (review test)"


class ReviewTestBase(TestCase):
    def setUp(self):
        self.agency = make_organization("Agência Sol")
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria", approval_without_login=True)
        self.clinic = Client.objects.create(organization=self.agency, name="Clínica")
        self.person = make_membership(self.agency, Role.CLIENT, username="cliente-padaria")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.person)
        add_client_contact(self.agency, self.clinic)  # someone who can approve, as sending to review needs (PRO-022)
        self.service = build_content_service()
        self.bakery_piece = self.create_piece(self.bakery, "Pão de queijo", card_text="texto-do-cartao-interno")
        self.clinic_piece = self.create_piece(self.clinic, "Clareamento")
        self.send_to_client_review(self.bakery_piece)
        self.send_to_client_review(self.clinic_piece)

    def create_piece(self, client, title, card_text=""):
        content_id = self.service.create(
            actor_for(self.owner),
            client_id=client.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title=title,
            content_format=ContentFormat.FEED.value,
            card_text=card_text,
            version=VersionData(caption="Legenda da peça"),
        )
        return ContentItem.objects.get(pk=content_id)

    def send_to_client_review(self, piece):
        owner = actor_for(self.owner)
        for state in (ContentState.PLANNED, ContentState.IN_PRODUCTION, ContentState.INTERNAL_REVIEW):
            self.service.move_to(owner, piece.pk, state)
        self.service.decide_internal(owner, piece.pk, approve=True, comment="")

    def state_of(self, piece):
        piece.refresh_from_db()
        return piece.state


class SignedInReviewPageTests(ReviewTestBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.person.user)

    def test_the_page_greets_with_the_agency_and_counts_the_waiting_posts(self):
        response = self.client.get(reverse("portal_list"))

        self.assertContains(response, "Agência Sol")
        self.assertContains(response, "1 post is waiting for you.")
        self.assertContains(response, "Pão de queijo")
        self.assertNotContains(response, "Clareamento")

    def test_a_card_shows_only_what_the_client_may_see(self):
        response = self.client.get(reverse("portal_list"))

        self.assertContains(response, "Legenda da peça")
        self.assertNotContains(response, "texto-do-cartao-interno")  # card text is internal (POR-012)

    def test_the_empty_state_when_nothing_waits(self):
        self.service.decide_client(actor_for(self.person), self.bakery_piece.pk, approve=True)

        response = self.client.get(reverse("portal_list"))

        self.assertContains(response, "No post is waiting for you. New posts will appear here.")

    def test_an_approved_post_moves_to_the_approved_tab(self):
        self.client.post(reverse("portal_review_decision", args=[self.bakery_piece.pk]), {"decision": "approve"})

        waiting = self.client.get(reverse("portal_list"))
        approved = self.client.get(reverse("portal_list"), {"tab": "approved"})

        self.assertNotContains(waiting, "Pão de queijo")
        self.assertContains(approved, "Pão de queijo")
        self.assertEqual(self.state_of(self.bakery_piece), ContentState.APPROVED.value)

    def test_the_network_filter_hides_other_networks_and_clear_filters_shows_only_when_filtered(self):
        unfiltered = self.client.get(reverse("portal_list"))
        filtered = self.client.get(reverse("portal_list"), {"network": "tiktok"})

        self.assertNotContains(unfiltered, "Clear filters")
        self.assertContains(filtered, "Clear filters")
        self.assertNotContains(filtered, "Pão de queijo")

    def test_the_calendar_view_groups_the_posts_by_day(self):
        response = self.client.get(reverse("portal_list"), {"view": "calendar"})

        self.assertContains(response, 'class="review-day"')
        self.assertContains(response, "Pão de queijo")

    def test_a_refused_decision_keeps_what_was_typed(self):
        response = self.client.post(
            reverse("portal_review_decision", args=[self.bakery_piece.pk]),
            {"comment": "obs-que-nao-pode-sumir"},  # no decision chosen: refused, and the card stays with the text
        )

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Choose approve or request changes.", status_code=400)
        self.assertContains(response, f'id="post-{self.bakery_piece.pk}"', status_code=400)
        self.assertContains(response, "obs-que-nao-pode-sumir", status_code=400)

    def test_request_changes_without_a_message_is_refused_and_nothing_changes(self):
        response = self.client.post(
            reverse("portal_review_decision", args=[self.bakery_piece.pk]),
            {"decision": "request_changes", "comment": ""},
        )

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Explain the changes you need.", status_code=400)
        self.assertEqual(self.state_of(self.bakery_piece), ContentState.CLIENT_REVIEW.value)

    def test_a_post_of_another_client_is_not_found(self):
        response = self.client.post(
            reverse("portal_review_decision", args=[self.clinic_piece.pk]), {"decision": "approve"}
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.state_of(self.clinic_piece), ContentState.CLIENT_REVIEW.value)

    def test_a_team_member_is_forbidden_on_the_portal(self):
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("portal_list"))

        self.assertEqual(response.status_code, 403)


class LinkReviewPageTests(ReviewTestBase):
    def setUp(self):
        super().setUp()
        self.link = links.create_link(self.owner, self.bakery)
        self.url = reverse("approval_link_page", args=[self.link.token])
        self.decide_url = reverse("approval_link_decide", args=[self.link.token, self.bakery_piece.pk])

    def test_the_link_shows_the_review_page_of_its_client_only(self):
        response = self.client.get(self.url, HTTP_USER_AGENT=UA)

        self.assertContains(response, "Pão de queijo")
        self.assertNotContains(response, "Clareamento")
        self.assertNotContains(response, "texto-do-cartao-interno")
        self.assertContains(response, f'action="{self.decide_url}#post-{self.bakery_piece.pk}"')

    def test_a_link_cannot_decide_on_another_clients_post(self):
        """POR-008, POR-018: a link holder cannot decide on a post of another client (ID swap refused)."""
        other = reverse("approval_link_decide", args=[self.link.token, self.clinic_piece.pk])

        response = self.client.post(other, {"decision": "approve", "typed_name": "Ana"})

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "This post is not available.", status_code=400)
        self.assertEqual(self.state_of(self.clinic_piece), ContentState.CLIENT_REVIEW.value)

    def test_an_approval_needs_the_typed_name(self):
        response = self.client.post(self.decide_url, {"decision": "approve", "typed_name": ""})

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Type your name and choose approve or request changes.", status_code=400)
        self.assertEqual(self.state_of(self.bakery_piece), ContentState.CLIENT_REVIEW.value)

    def test_one_link_approval_approves_the_post_and_records_the_evidence(self):
        response = self.client.post(
            self.decide_url, {"decision": "approve", "typed_name": "  Ana Souza "}, HTTP_USER_AGENT=UA,
            HTTP_X_FORWARDED_FOR="203.0.113.5",
        )

        self.assertRedirects(response, self.url)
        self.assertEqual(self.state_of(self.bakery_piece), ContentState.APPROVED.value)
        approval = Approval.objects.get(content=self.bakery_piece, method=ApprovalMethod.LINK.value)
        self.assertIsNone(approval.actor)
        self.assertEqual(approval.typed_name, "Ana Souza")
        self.assertEqual(approval.ip_address, "203.0.113.5")
        self.assertEqual(approval.user_agent, UA)
        self.assertEqual(approval.approval_link_id, self.link.pk)
        self.assertEqual(approval.version.number, 1)

    def test_a_request_for_changes_through_the_link_needs_a_message_and_records_the_evidence(self):
        refused = self.client.post(self.decide_url, {"decision": "request_changes", "typed_name": "Ana", "comment": ""})
        accepted = self.client.post(
            self.decide_url, {"decision": "request_changes", "typed_name": "Ana", "comment": "Trocar a foto"}
        )

        self.assertEqual(refused.status_code, 400)
        self.assertEqual(accepted.status_code, 302)
        self.assertEqual(self.state_of(self.bakery_piece), ContentState.CHANGES_REQUESTED.value)
        approval = Approval.objects.get(content=self.bakery_piece, method=ApprovalMethod.LINK.value)
        self.assertEqual(approval.comment, "Trocar a foto")
        self.assertEqual(approval.typed_name, "Ana")

    def test_without_approval_without_login_the_decision_is_refused_and_nothing_is_recorded(self):
        self.bakery.approval_without_login = False
        self.bakery.save(update_fields=["approval_without_login"])

        response = self.client.post(self.decide_url, {"decision": "approve", "typed_name": "Ana"})

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.state_of(self.bakery_piece), ContentState.CLIENT_REVIEW.value)
        self.assertFalse(Approval.objects.filter(content=self.bakery_piece, method=ApprovalMethod.LINK.value).exists())

    def test_without_approval_without_login_the_link_shows_a_sign_in_page_and_no_posts(self):
        self.bakery.approval_without_login = False
        self.bakery.save(update_fields=["approval_without_login"])

        response = self.client.get(self.url)

        self.assertTemplateUsed(response, "portal/link_signin.html")
        self.assertNotContains(response, "Pão de queijo")

    def test_a_revoked_link_cannot_decide(self):
        links.revoke_link(self.owner, self.bakery)

        response = self.client.post(self.decide_url, {"decision": "approve", "typed_name": "Ana"})

        self.assertContains(response, "This link is no longer valid.", status_code=404)
        self.assertEqual(self.state_of(self.bakery_piece), ContentState.CLIENT_REVIEW.value)

    def test_a_decision_is_rate_limited_like_a_visit(self):
        with mock.patch.object(link_views, "LIMIT_PER_LINK", 1):
            self.client.get(self.url)
            response = self.client.post(self.decide_url, {"decision": "approve", "typed_name": "Ana"})

        self.assertEqual(response.status_code, 429)
        self.assertEqual(self.state_of(self.bakery_piece), ContentState.CLIENT_REVIEW.value)

    def test_the_link_page_declares_it_is_not_indexed_and_sends_same_origin_referrer(self):
        response = self.client.get(self.url)

        self.assertEqual(response["Referrer-Policy"], "same-origin")
        self.assertEqual(response["X-Robots-Tag"], "noindex")


class WholePostOnTheReviewPageTests(ReviewTestBase):
    """Whoever approves reads the call to action and the script too, signed in or by the link (POR-012, D-221)."""

    def both_pages(self):
        link = links.create_link(self.owner, self.bakery)
        by_link = HttpClient().get(reverse("approval_link_page", args=[link.token]))
        self.client.force_login(self.person.user)
        return {"link": by_link, "signed in": self.client.get(reverse("portal_list"))}

    def test_the_call_to_action_and_the_script_show_when_filled(self):
        self.bakery_piece.versions.update(cta="Peça pelo site", script="Cena 1: o forno abre")
        for who, response in self.both_pages().items():
            with self.subTest(who=who):
                self.assertContains(response, "Peça pelo site")
                self.assertContains(response, "Cena 1: o forno abre")

    def test_empty_ones_leave_no_label(self):
        for who, response in self.both_pages().items():
            with self.subTest(who=who):
                self.assertNotContains(response, "Call to action:")
                self.assertNotContains(response, "Script:")


class LinkPageCsrfTests(ReviewTestBase):
    """SEC-022 and D-154: the link page is sent same-origin, and the POSTs from that page pass the CSRF check."""

    def setUp(self):
        super().setUp()
        self.link = links.create_link(self.owner, self.bakery)
        self.page_url = reverse("approval_link_page", args=[self.link.token])
        self.decide_url = reverse("approval_link_decide", args=[self.link.token, self.bakery_piece.pk])
        self.visitor = HttpClient(enforce_csrf_checks=True)  # a browser that is not signed in

    def test_the_link_page_is_sent_same_origin(self):
        response = self.visitor.get(self.page_url, HTTP_USER_AGENT=UA)

        self.assertEqual(response["Referrer-Policy"], "same-origin")

    def test_a_decision_posted_from_the_link_page_with_its_token_is_recorded(self):
        page = self.visitor.get(self.page_url, HTTP_USER_AGENT=UA)
        token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page.content.decode()).group(1)

        response = self.visitor.post(
            self.decide_url,
            {"csrfmiddlewaretoken": token, "decision": "approve", "typed_name": "Ana"},
            HTTP_ORIGIN="http://testserver",  # what Chromium sends for a same-origin POST under same-origin
            HTTP_REFERER=f"http://testserver{self.page_url}",
            HTTP_USER_AGENT=UA,
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.state_of(self.bakery_piece), ContentState.APPROVED.value)

    def test_a_decision_without_the_page_token_is_refused_by_csrf(self):
        self.visitor.get(self.page_url, HTTP_USER_AGENT=UA)

        response = self.visitor.post(self.decide_url, {"decision": "approve", "typed_name": "Ana"},
                                     HTTP_USER_AGENT=UA)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.state_of(self.bakery_piece), ContentState.CLIENT_REVIEW.value)


class PortalReviewPagingTests(ReviewTestBase):
    """Long lists are paged, so a client with many posts sees all of them (Igor, 2026-12-28)."""

    def setUp(self):
        super().setUp()
        self.client.force_login(self.person.user)
        for number in range(11):  # 12 posts waiting for the bakery in all (one from setUp)
            piece = self.create_piece(self.bakery, f"Post extra {number:02d}")
            self.send_to_client_review(piece)

    def test_the_waiting_posts_are_paged_and_every_post_is_reachable(self):
        first = self.client.get(reverse("portal_list"))
        second = self.client.get(reverse("portal_list"), {"page": 2})

        self.assertEqual(len(first.context["page"].items), 10)
        self.assertEqual(len(second.context["page"].items), 2)
        self.assertContains(first, "Page 1 of 2")
        self.assertContains(second, "Page 2 of 2")
        self.assertEqual(first.context["page"].waiting_count, 12)

    def test_a_bad_page_number_shows_the_first_page(self):
        response = self.client.get(reverse("portal_list"), {"page": "x"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page"].listing.number, 1)
