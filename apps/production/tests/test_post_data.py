"""Post data (DLV-032): networks, one format, assignees, card text and art reference, planned date at creation.

Cites PRO-002 (post fields), PRO-015 (planned date), PRO-046 (networks),
PRO-047 (format, G-06), PRO-048 (card text, art reference),
PRO-049 (assignees), PRO-052 (what the client sees), D-56 to D-60.
"""

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.actors import actor_for
from apps.core.exceptions import DomainError
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.composition import build_content_service
from apps.production.domain.content import ContentFormat, Network, VersionData
from apps.production.models import ContentItem, ContentNetwork
from apps.production.tests.board_helpers import board_items
from apps.production.tests.post_data import PLANNED_FOR, send_to_client


class PostRulesTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.creative = make_membership(self.agency, Role.CREATIVE, username="bia")
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria", client_approval_required=False)
        self.service = build_content_service()

    def create(self, **overrides):
        data = {
            "client_id": self.bakery.pk,
            "title": "Carrossel",
            "networks": [Network.INSTAGRAM.value],
            "content_format": ContentFormat.CAROUSEL.value,
            "assignee_ids": [self.owner.user_id],
            "planned_for": PLANNED_FOR,
            "version": VersionData(caption="x"),
        }
        data.update(overrides)
        return self.service.create(actor_for(self.owner), **data)

    def test_the_five_networks_are_offered(self):
        self.assertEqual(
            Network.values(),
            ["instagram", "facebook", "tiktok", "youtube", "linkedin", "whatsapp", "telegram", "twitter"],
        )

    def test_the_nine_formats_are_offered(self):
        self.assertEqual(
            ContentFormat.values(),
            ["static", "carousel", "reels", "trial_reels", "shorts", "lofi", "story", "script", "article"],
        )

    def test_a_post_needs_a_planned_date(self):
        with self.assertRaisesMessage(DomainError, "Enter the planned date."):
            self.create(planned_for=None)
        self.assertFalse(ContentItem.objects.filter(title="Carrossel").exists())

    def test_a_post_needs_at_least_one_network(self):
        with self.assertRaisesMessage(DomainError, "Choose at least one network."):
            self.create(networks=[])

    def test_a_post_needs_at_least_one_assignee(self):
        with self.assertRaisesMessage(DomainError, "Choose at least one person responsible."):
            self.create(assignee_ids=[])

    def test_an_unknown_network_or_format_is_refused(self):
        with self.assertRaises(ValueError):
            self.create(networks=["myspace"])
        with self.assertRaises(ValueError):
            self.create(content_format="tiktok_video")

    def test_several_networks_are_saved_once_each(self):
        content_id = self.create(networks=["tiktok", "instagram", "tiktok"], content_format=ContentFormat.REELS.value)
        networks = sorted(ContentNetwork.objects.filter(content_id=content_id).values_list("network", flat=True))
        self.assertEqual(networks, ["instagram", "tiktok"])

    def test_several_assignees_are_saved_and_all_of_them_are_kept(self):
        content_id = self.create(assignee_ids=[self.owner.user_id, self.creative.user_id])
        item = ContentItem.objects.get(pk=content_id)
        self.assertEqual(
            sorted(item.assignees.values_list("pk", flat=True)),
            sorted([self.owner.user_id, self.creative.user_id]),
        )

    def test_an_assignee_from_another_agency_is_refused(self):
        stranger = make_owner(make_organization("Outra agência"))
        message = "Each person responsible must be a member of the same organization."
        with self.assertRaisesMessage(DomainError, message):
            self.create(assignee_ids=[stranger.user_id])

    def test_card_text_and_art_reference_are_saved(self):
        content_id = self.create(card_text="Slide 1 — Slide 2", art_reference="https://drive.example/pasta")
        item = ContentItem.objects.get(pk=content_id)
        self.assertEqual(item.card_text, "Slide 1 — Slide 2")
        self.assertEqual(item.art_reference, "https://drive.example/pasta")

    def test_a_new_post_with_internal_fields_has_one_version(self):
        # PRO-051: internal fields are not part of a version. The repository only inserts versions it
        # has not saved yet, so a create with internal fields has exactly one version.
        content_id = self.create(card_text="interno", art_reference="pasta")
        self.assertEqual(ContentItem.objects.get(pk=content_id).versions.count(), 1)

    def test_duplicating_keeps_networks_assignees_date_and_internal_fields(self):
        original_id = self.create(
            networks=["instagram", "linkedin"],
            assignee_ids=[self.creative.user_id],
            card_text="texto",
            art_reference="arte",
        )
        self.client.force_login(self.owner.user)
        response = self.client.post(reverse("content_duplicate", args=[original_id]))
        self.assertEqual(response.status_code, 302)
        copy = ContentItem.objects.exclude(pk=original_id).get()
        self.assertEqual(
            sorted(copy.networks.values_list("network", flat=True)), ["instagram", "linkedin"]
        )
        self.assertEqual(list(copy.assignees.values_list("pk", flat=True)), [self.creative.user_id])
        self.assertEqual(copy.planned_for, PLANNED_FOR)
        self.assertEqual(copy.card_text, "texto")
        self.assertEqual(copy.art_reference, "arte")

    def test_a_network_filter_on_the_board_finds_pieces_with_that_network(self):
        both = self.create(networks=["instagram", "tiktok"], title="Dois", content_format=ContentFormat.REELS.value)
        self.create(networks=["youtube"], title="Só YouTube", content_format=ContentFormat.SHORTS.value)
        self.client.force_login(self.owner.user)
        response = self.client.get(reverse("content_board"), {"network": "tiktok"})
        titles = {item.title for item in board_items(response)}
        self.assertEqual(titles, {"Dois"})
        self.assertTrue(ContentItem.objects.filter(pk=both).exists())


class ClientNeverSeesInternalFieldsTests(TestCase):
    def test_the_portal_hides_card_text_art_reference_and_assignees(self):
        agency = make_organization()
        owner = make_owner(agency)
        bakery = Client.objects.create(organization=agency, name="Padaria", client_approval_required=False)
        shopper = make_membership(agency, Role.CLIENT, username="cliente")
        ClientAccess.objects.create(organization=agency, client=bakery, membership=shopper)
        assignee = make_membership(agency, Role.CREATIVE, username="interna")
        content_id = build_content_service().create(
            actor_for(owner),
            client_id=bakery.pk,
            title="Post visível",
            networks=["instagram"],
            content_format=ContentFormat.FEED.value,
            assignee_ids=[assignee.user_id],
            planned_for=PLANNED_FOR,
            card_text="TEXTO-INTERNO-SECRETO",
            art_reference="ARTE-INTERNA-SECRETA",
            version=VersionData(caption="Legenda pública"),
        )
        send_to_client(owner, content_id)
        self.client.force_login(shopper.user)

        detail = self.client.get(reverse("portal_detail", args=[content_id]))
        listing = self.client.get(reverse("portal_list"))

        for response in (detail, listing):
            self.assertEqual(response.status_code, 200)
            self.assertNotContains(response, "TEXTO-INTERNO-SECRETO")
            self.assertNotContains(response, "ARTE-INTERNA-SECRETA")
            self.assertNotContains(response, assignee.user.email)
        self.assertContains(detail, "Legenda pública")
        self.assertContains(detail, "Instagram")


class PostDataMigrationTests(TransactionTestCase):
    """0010: channel becomes networks, owner becomes assignee, and TikTok video becomes Reels on TikTok."""

    before = ("production", "0009_board_columns")
    after = ("production", "0010_post_networks_assignees")

    def test_existing_pieces_are_mapped(self):
        executor = MigrationExecutor(connection)
        executor.migrate([self.before])
        old = executor.loader.project_state([self.before]).apps

        agency = make_organization()
        owner = make_owner(agency)
        creator = make_membership(agency, Role.CREATIVE, username="criadora")
        bakery = Client.objects.create(organization=agency, name="Padaria", client_approval_required=False)

        OldItem = old.get_model("production", "ContentItem")
        OldVersion = old.get_model("production", "ContentVersion")
        organization_id = agency.pk

        def piece(title, channel, fmt, owner_id=None, version_creator=None):
            item = OldItem.objects.create(
                organization_id=organization_id, client_id=bakery.pk, title=title, channel=channel,
                content_format=fmt, state="draft", owner_id=owner_id, client_approval_required=False,
            )
            OldVersion.objects.create(
                organization_id=organization_id, content=item, number=1, caption="x",
                created_by_id=version_creator,
            )
            return item.pk

        feed_by_owner = piece("Feed da dona", "instagram", "feed", owner_id=owner.user_id)
        video = piece("Vídeo TikTok", "instagram", "tiktok_video", owner_id=None, version_creator=creator.user_id)
        story_nobody = piece("Story sem dona", "tiktok", "story")

        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate([self.after])
        # Read through the historical model: the current one has columns added after this migration.
        Piece = executor.loader.project_state([self.after]).apps.get_model("production", "ContentItem")
        try:
            feed = Piece.objects.get(pk=feed_by_owner)
            self.assertEqual([n.network for n in feed.networks.all()], ["instagram"])
            self.assertEqual(list(feed.assignees.values_list("pk", flat=True)), [owner.user_id])
            self.assertEqual(feed.content_format, "static")

            video_item = Piece.objects.get(pk=video)
            self.assertEqual(sorted(n.network for n in video_item.networks.all()), ["instagram", "tiktok"])
            self.assertEqual(video_item.content_format, "reels")
            self.assertEqual(list(video_item.assignees.values_list("pk", flat=True)), [creator.user_id])

            story = Piece.objects.get(pk=story_nobody)
            self.assertEqual([n.network for n in story.networks.all()], ["tiktok"])
            self.assertEqual(story.assignees.count(), 0)
        finally:
            executor = MigrationExecutor(connection)
            executor.migrate(executor.loader.graph.leaf_nodes())
