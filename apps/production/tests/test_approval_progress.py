"""The team's view of a client's approval (DLV-035, PRO-039, PRO-044, PRO-045) and the manual approval on the
client's behalf. The rule itself is in tests/domain/test_approval_rules.py."""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.actors import actor_for
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.composition import build_content_service
from apps.production.domain.content import ApprovalMethod, ContentFormat, VersionData
from apps.production.domain.states import ContentState
from apps.production.models import ApprovalView, ContentItem
from apps.production.tests.post_data import PLANNED_FOR


class ApprovalProgressTestCase(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")
        self.client_record = Client.objects.create(
            organization=self.agency, name="Padaria", client_approval_required=True
        )
        self.people = []
        for name in ("ana", "bruno", "carla"):
            person = make_membership(self.agency, Role.CLIENT, username=f"cliente-{name}")
            ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=person)
            self.people.append(person)
        ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=self.creative)
        self.service = build_content_service()
        self.piece = self.in_client_review()

    def set_rule(self, mode, minimum=1):
        self.client_record.approval_mode = mode
        self.client_record.approval_minimum = minimum
        self.client_record.save()

    def in_client_review(self):
        piece = self.service.create(
            actor_for(self.owner),
            client_id=self.client_record.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title="Pão de queijo",
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Legenda"),
        )
        owner = actor_for(self.owner)
        for state in (ContentState.PLANNED, ContentState.IN_PRODUCTION, ContentState.INTERNAL_REVIEW):
            self.service.move_to(owner, piece, state)
        self.service.decide_internal(owner, piece, approve=True)
        return piece

    def row(self):
        return ContentItem.objects.get(pk=self.piece)

    def team_page(self):
        self.client.force_login(self.owner.user)
        return self.client.get(reverse("content_detail", args=[self.piece]))

    def manual_approval(self, approvers, reason="WhatsApp, 17 Dec"):
        self.client.force_login(self.owner.user)
        return self.client.post(
            reverse("content_manual_approval", args=[self.piece]),
            {"approvers": [str(p.user_id) for p in approvers], "reason": reason},
        )


class TeamPanelTests(ApprovalProgressTestCase):
    def test_the_piece_page_shows_how_many_approved_and_who_is_still_to_approve(self):
        self.set_rule("all")

        response = self.team_page()

        self.assertContains(response, "Client approvals: 0 of 3 so far for this version.")
        self.assertContains(response, "cliente-ana@example.com")

    def test_a_portal_open_is_recorded_and_the_team_sees_first_and_last_time(self):
        self.client.force_login(self.people[0].user)
        self.client.get(reverse("portal_detail", args=[self.piece]))
        self.client.get(reverse("portal_detail", args=[self.piece]))

        self.assertEqual(ApprovalView.objects.filter(content_id=self.piece, viewer=self.people[0].user).count(), 2)
        response = self.team_page()
        self.assertContains(response, "Who saw this version")
        self.assertContains(response, "first seen")
        self.assertContains(response, "last seen")

    def test_the_client_never_sees_the_team_panel_or_who_else_opened_the_post(self):
        self.client.force_login(self.people[0].user)
        self.client.get(reverse("portal_detail", args=[self.piece]))

        self.client.force_login(self.people[1].user)
        response = self.client.get(reverse("portal_detail", args=[self.piece]))

        self.assertNotContains(response, "first seen")
        self.assertNotContains(response, "Who saw this version")

    def test_requested_changes_show_on_the_team_panel(self):
        self.service.decide_client(actor_for(self.people[0]), self.piece, approve=False, comment="Mais cores")

        response = self.team_page()

        self.assertContains(response, "Asked for changes")
        self.assertContains(response, "Mais cores")


class ManualApprovalTests(ApprovalProgressTestCase):
    def test_a_manual_approval_on_the_clients_behalf_is_marked_manual_and_audited(self):
        self.set_rule("any")

        response = self.manual_approval([self.people[0]])

        self.assertRedirects(response, reverse("content_detail", args=[self.piece]))
        self.assertEqual(self.row().state, ContentState.APPROVED.value)
        approval = self.row().approvals.get(stage="client")
        self.assertEqual(approval.method, ApprovalMethod.MANUAL.value)
        self.assertEqual(approval.recorded_by_id, self.owner.user_id)
        event = AuditEvent.objects.get(
            action="content.approval_recorded", entity_id=self.piece, metadata__method="manual"
        )
        self.assertEqual(event.actor_id, self.owner.user_id)

    def test_with_every_person_needed_each_manual_approval_counts_once(self):
        self.set_rule("all")

        self.manual_approval([self.people[0]])
        self.assertEqual(self.row().state, ContentState.CLIENT_REVIEW.value)
        self.assertContains(self.team_page(), "Client approvals: 1 of 3 so far for this version.")

        self.manual_approval([self.people[0]])
        self.assertEqual(self.row().state, ContentState.CLIENT_REVIEW.value)

        self.manual_approval([self.people[1], self.people[2]])
        self.assertEqual(self.row().state, ContentState.APPROVED.value)

    def test_with_a_minimum_of_two_one_approval_waits_and_two_approve(self):
        self.set_rule("minimum", minimum=2)

        self.manual_approval([self.people[0]])
        self.assertEqual(self.row().state, ContentState.CLIENT_REVIEW.value)

        self.manual_approval([self.people[1]])
        self.assertEqual(self.row().state, ContentState.APPROVED.value)

    def test_a_manual_approval_needs_where_it_came_from(self):
        self.set_rule("any")

        self.manual_approval([self.people[0]], reason="")

        self.assertEqual(self.row().state, ContentState.CLIENT_REVIEW.value)

    def test_a_manual_approval_needs_a_person_of_this_client(self):
        self.set_rule("any")

        self.manual_approval([self.owner])

        self.assertEqual(self.row().state, ContentState.CLIENT_REVIEW.value)

    def test_a_creative_cannot_record_an_approval_on_the_clients_behalf(self):
        self.set_rule("any")
        self.client.force_login(self.creative.user)

        response = self.client.post(
            reverse("content_manual_approval", args=[self.piece]),
            {"approvers": [str(self.people[0].user_id)], "reason": "WhatsApp"},
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.row().state, ContentState.CLIENT_REVIEW.value)

    def test_the_form_is_not_offered_to_a_creative(self):
        self.client.force_login(self.creative.user)

        response = self.client.get(reverse("content_detail", args=[self.piece]))

        self.assertNotContains(response, reverse("content_manual_approval", args=[self.piece]))

class BoardCardTests(ApprovalProgressTestCase):
    """PRO-053: the card says what the client's side is waiting for."""

    def card(self):
        self.client.force_login(self.owner.user)
        return self.client.get(reverse("content_board"))

    def test_the_card_counts_the_approvals_and_names_the_format(self):
        self.set_rule("all")
        self.assertContains(self.card(), f"0 of {len(self.people)} approved")
        self.assertContains(self.card(), '<small class="board-formats">Static</small>')

        self.manual_approval([self.people[0]])
        self.assertContains(self.card(), f"1 of {len(self.people)} approved")

    def test_a_card_in_adjustment_shows_the_latest_request(self):
        service = build_content_service()
        service.decide_client(actor_for(self.people[0]), self.piece, approve=False, comment="Trocar a foto")
        page = self.card()
        self.assertContains(page, "Trocar a foto")
        self.assertNotContains(page, "board-approval")
