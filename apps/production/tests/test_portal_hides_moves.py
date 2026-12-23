"""The client never sees internal moves, their reasons or the team's board history (PRO-050, PRO-051, D-60).

A post moved on the board with an internal reason stays invisible to the client in the portal.
The reason below is a marker used only by this test.
"""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.actors import actor_for
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.board_settings import active_columns
from apps.production.composition import build_content_service
from apps.production.domain.board import ColumnKind
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.tests.post_data import PLANNED_FOR

INTERNAL_REASON = "MOTIVO-MOVIMENTO-INTERNO"


class PortalHidesMovesTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria", client_approval_required=False)
        self.shopper = make_membership(self.agency, Role.CLIENT, username="cliente-movimento")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.shopper)
        self.content_id = build_content_service().create(
            actor_for(self.owner),
            client_id=self.bakery.pk,
            title="Post visível",
            networks=["instagram"],
            content_format=ContentFormat.FEED.value,
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            version=VersionData(caption="Legenda pública"),
        )
        self.client.force_login(self.owner.user)
        column = next(c for c in active_columns(self.agency.pk) if c.kind == ColumnKind.ADJUSTMENT.value)
        self.client.post(
            reverse("content_move", args=[self.content_id]),
            {"column": str(column.pk), "reason": INTERNAL_REASON, "next": reverse("content_board")},
        )
        self.client.logout()
        self.client.force_login(self.shopper.user)

    def test_the_client_can_open_the_post_but_not_the_move_or_its_reason(self):
        detail = self.client.get(reverse("portal_detail", args=[self.content_id]))
        listing = self.client.get(reverse("portal_list"))

        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "Legenda pública")
        for response in (detail, listing):
            self.assertNotContains(response, INTERNAL_REASON)
            self.assertNotContains(response, "Card moved")

    def test_the_team_history_does_show_the_move_and_its_reason(self):
        """Proves the move really happened: the owner sees it in the team's status history."""
        self.client.logout()
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("content_edit", args=[self.content_id]) + "?tab=status")

        self.assertContains(response, INTERNAL_REASON)
