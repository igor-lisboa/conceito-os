"""Client portal: what a client can see and decide, and what stays hidden."""

import datetime as dt

from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.actors import actor_for
from apps.core.testing import add_client_contact, make_membership, make_organization, make_owner
from apps.notifications.models import Notification
from apps.production.comments import add_chat_message
from apps.production.composition import build_content_service
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.domain.states import ContentState
from apps.production.models import ApprovalView, ContentItem
from apps.production.tests.post_data import PLANNED_FOR
from apps.reports.models import MetricEntry


class PortalTests(TestCase):
    def setUp(self):
        self.agency = make_organization("Agência A")
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.clinic = Client.objects.create(organization=self.agency, name="Clínica")
        self.client_user = make_membership(self.agency, Role.CLIENT)
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.client_user)
        add_client_contact(self.agency, self.clinic)
        self.service = build_content_service()

        self.bakery_piece = self.create_piece(self.bakery, "Pão de queijo")
        self.clinic_piece = self.create_piece(self.clinic, "Clareamento")
        self.send_to_client_review(self.bakery_piece, comment_internal="Ajustar tom: segredo-interno")
        self.send_to_client_review(self.clinic_piece)

    def create_piece(self, client, title):
        content_id = self.service.create(
            actor_for(self.owner),
            client_id=client.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title=title,
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Legenda da peça"),
        )
        return ContentItem.objects.get(pk=content_id)

    def send_to_client_review(self, piece, comment_internal=""):
        owner = actor_for(self.owner)
        self.service.move_to(owner, piece.pk, ContentState.PLANNED)
        self.service.move_to(owner, piece.pk, ContentState.IN_PRODUCTION)
        self.service.move_to(owner, piece.pk, ContentState.INTERNAL_REVIEW)
        self.service.decide_internal(owner, piece.pk, approve=True, comment=comment_internal)

    def test_client_list_shows_only_their_brand_pieces_in_review(self):
        self.client.force_login(self.client_user.user)
        response = self.client.get(reverse("portal_list"))

        self.assertContains(response, "Pão de queijo")
        self.assertNotContains(response, "Clareamento")

    # POR-010
    def test_client_cannot_open_another_brands_piece(self):
        self.client.force_login(self.client_user.user)
        response = self.client.get(reverse("portal_detail", args=[self.clinic_piece.pk]))
        self.assertEqual(response.status_code, 404)

    def test_internal_comments_never_reach_the_portal(self):
        self.client.force_login(self.client_user.user)
        response = self.client.get(reverse("portal_detail", args=[self.bakery_piece.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "segredo-interno")

    def test_client_approves_through_the_portal(self):
        self.client.force_login(self.client_user.user)
        self.client.post(
            reverse("portal_detail", args=[self.bakery_piece.pk]),
            {"decision": "approve", "comment": ""},
        )

        self.bakery_piece.refresh_from_db()
        self.assertEqual(self.bakery_piece.state, ContentState.APPROVED)

    def test_requesting_changes_without_a_comment_changes_nothing(self):
        self.client.force_login(self.client_user.user)
        self.client.post(
            reverse("portal_detail", args=[self.bakery_piece.pk]),
            {"decision": "request_changes", "comment": ""},
            follow=True,
        )

        self.bakery_piece.refresh_from_db()
        self.assertEqual(self.bakery_piece.state, ContentState.CLIENT_REVIEW)

    def test_requesting_changes_with_a_comment_is_recorded(self):
        self.client.force_login(self.client_user.user)
        self.client.post(
            reverse("portal_detail", args=[self.bakery_piece.pk]),
            {"decision": "request_changes", "comment": "Mais leve, por favor"},
        )

        self.bakery_piece.refresh_from_db()
        self.assertEqual(self.bakery_piece.state, ContentState.CHANGES_REQUESTED)
        response = self.client.get(reverse("portal_detail", args=[self.bakery_piece.pk]))
        self.assertContains(response, "Mais leve, por favor")

    # POR-029 (D-189): the client reads what the team sent, never what the team is still working on.

    def open_as_client(self, piece):
        self.client.force_login(self.client_user.user)
        return self.client.get(reverse("portal_detail", args=[piece.pk]))

    def test_a_post_that_was_never_sent_is_not_found_and_takes_no_message(self):
        draft = self.create_piece(self.bakery, "Rascunho secreto")

        self.assertEqual(self.open_as_client(draft).status_code, 404)
        self.assertEqual(self.client.get(reverse("portal_chat_thread", args=[draft.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("portal_comment", args=[draft.pk]), {"body": "oi"}).status_code, 404)

    def test_while_the_team_reworks_it_the_client_reads_the_version_they_decided_on(self):
        self.service.decide_client(
            actor_for(self.client_user), self.bakery_piece.pk, approve=False, comment="Mais leve, por favor"
        )
        self.service.add_version(actor_for(self.owner), self.bakery_piece.pk, VersionData(caption="AINDA-SEM-REVISAO"))

        response = self.open_as_client(self.bakery_piece)

        self.assertContains(response, "Legenda da peça")
        self.assertContains(response, "Your agency is working on this post")
        self.assertNotContains(response, "AINDA-SEM-REVISAO")
        self.assertFalse(ApprovalView.objects.filter(version__caption="AINDA-SEM-REVISAO").exists())

    def test_a_message_from_the_team_opens_the_chat_but_not_the_draft(self):
        draft = self.create_piece(self.bakery, "Ideia nova")
        add_chat_message(draft, "Qual foto você prefere?", author=self.owner.user)

        response = self.open_as_client(draft)

        self.assertContains(response, "Qual foto você prefere?")
        self.assertNotContains(response, "Legenda da peça")

    def test_the_page_of_a_reworked_post_shows_nothing_from_the_new_version(self):
        actor = actor_for(self.owner)
        self.service.decide_client(
            actor_for(self.client_user), self.bakery_piece.pk, approve=False, comment="Mais leve, por favor"
        )
        self.service.add_version(
            actor, self.bakery_piece.pk, VersionData(caption="Nova", title="TITULO-NOVO")
        )
        self.assertEqual(ContentItem.objects.get(pk=self.bakery_piece.pk).title, "TITULO-NOVO")

        response = self.open_as_client(self.bakery_piece)

        self.assertContains(response, "Pão de queijo")
        self.assertNotContains(response, "TITULO-NOVO")

    def test_a_chat_message_does_not_tell_the_client_the_title_of_an_unsent_post(self):
        draft = self.create_piece(self.bakery, "TITULO-SECRETO")
        self.client.force_login(self.owner.user)
        self.client.post(reverse("content_chat", args=[draft.pk]), {"body": "Qual foto?"})

        sent = Notification.objects.get(recipient=self.client_user.user, kind="chat_message")
        self.assertNotIn("TITULO-SECRETO", str(vars(sent)))
        self.assertNotIn("TITULO-SECRETO", "".join(message.subject + message.body for message in mail.outbox))

    def test_the_post_page_shows_its_date(self):
        """POR-012."""
        response = self.open_as_client(self.bakery_piece)
        self.assertEqual(response.context["client_date"], self.bakery_piece.planned_for)

    def test_the_calendar_leaves_out_a_post_the_team_took_back(self):
        """A post keeps its old time when its publication is undone and the team works on it again."""
        later = timezone.now() + dt.timedelta(days=3)
        ContentItem.objects.filter(pk=self.bakery_piece.pk).update(state="scheduled", scheduled_for=later)
        self.client.force_login(self.client_user.user)
        self.assertContains(self.client.get(reverse("portal_calendar")), "Pão de queijo")

        ContentItem.objects.filter(pk=self.bakery_piece.pk).update(state="in_production")
        self.assertNotContains(self.client.get(reverse("portal_calendar")), "Pão de queijo")

    def test_the_results_open_on_the_latest_month_with_a_figure(self):
        """POR-030."""
        MetricEntry.objects.create(
            organization=self.agency, client=self.bakery, platform="instagram", metric="reach",
            month=dt.date(2026, 3, 1), value=777, created_by=self.owner.user,
        )
        self.client.force_login(self.client_user.user)

        opened = self.client.get(reverse("portal_results"))
        self.assertEqual(opened.context["month"], dt.date(2026, 3, 1))
        self.assertContains(opened, "777")
        self.assertContains(opened, "?month=2026-02")
        self.assertNotContains(self.client.get(reverse("portal_results"), {"month": "2026-02"}), "777")
        self.assertEqual(self.client.get(reverse("portal_results"), {"month": "0001-99"}).status_code, 200)

    def test_internal_user_cannot_use_the_portal(self):
        self.client.force_login(self.owner.user)
        response = self.client.get(reverse("portal_list"))
        self.assertEqual(response.status_code, 403)
