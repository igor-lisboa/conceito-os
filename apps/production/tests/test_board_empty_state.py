"""The empty content board (D-132, SCR-044, UXC-36, DLV-217).

A board with no post says so and offers the "New content" button. The button goes to the post form.
"""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.actors import actor_for
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.composition import build_content_service
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.tests.post_data import PLANNED_FOR

EMPTY_HEADING = "No post yet. Create the first post."


class EmptyBoardTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.client.force_login(self.owner.user)

    def test_an_empty_board_says_so_and_offers_the_new_content_button(self):
        response = self.client.get(reverse("content_board"))

        self.assertContains(response, EMPTY_HEADING)
        self.assertContains(response, f'href="{reverse("content_create")}"')
        self.assertContains(response, "New content")

    def test_a_board_with_a_post_does_not_show_the_empty_state(self):
        build_content_service().create(
            actor_for(self.owner),
            client_id=self.bakery.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title="Primeiro",
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Legenda"),
        )

        response = self.client.get(reverse("content_board"))

        self.assertNotContains(response, EMPTY_HEADING)

    def test_a_filter_that_matches_nothing_is_not_the_empty_board(self):
        response = self.client.get(reverse("content_board"), {"client": str(self.bakery.pk), "state": ""})

        self.assertNotContains(response, EMPTY_HEADING)

    def test_a_creative_sees_the_same_empty_state(self):
        creative = make_membership(self.agency, Role.CREATIVE, username="criativa-vazia")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=creative)
        self.client.force_login(creative.user)

        response = self.client.get(reverse("content_board"))

        self.assertContains(response, EMPTY_HEADING)
