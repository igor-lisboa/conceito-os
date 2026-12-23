"""Formats per network (PRO-046, PRO-047, PRO-056, D-135, DLV-221).

A post's one format must be allowed on every network the post has. The table is in the domain (ALLOWED_FORMATS).
"""

from django.test import SimpleTestCase, TestCase

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.actors import actor_for
from apps.core.exceptions import DomainError
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.composition import build_content_service
from apps.production.domain.content import ALLOWED_FORMATS, ContentFormat, Network, VersionData, check_network_formats
from apps.production.forms import network_format_help
from apps.production.tests.post_data import PLANNED_FOR


class NetworkFormatRuleTests(SimpleTestCase):
    def test_every_network_has_a_row_in_the_table(self):
        self.assertEqual(set(ALLOWED_FORMATS), set(Network))

    def test_the_three_new_networks_are_in_the_enum(self):
        self.assertEqual(Network.WHATSAPP.value, "whatsapp")
        self.assertEqual(Network.TELEGRAM.value, "telegram")
        self.assertEqual(Network.TWITTER.value, "twitter")

    def test_a_format_allowed_on_every_network_passes(self):
        check_network_formats([Network.INSTAGRAM, Network.TIKTOK], ContentFormat.REELS)

    def test_a_format_refused_by_one_network_names_that_network(self):
        with self.assertRaises(DomainError) as raised:
            check_network_formats([Network.INSTAGRAM, Network.TIKTOK], ContentFormat.CAROUSEL)

        self.assertEqual(raised.exception.params["networks"], "TikTok")

    def test_twitter_only_takes_static(self):
        check_network_formats([Network.TWITTER], ContentFormat.FEED)
        with self.assertRaises(DomainError):
            check_network_formats([Network.TWITTER], ContentFormat.STORY)

    def test_the_form_help_lists_what_each_network_allows(self):
        help_text = network_format_help()
        self.assertIn("Twitter (X): Static", help_text)
        self.assertIn("YouTube: Shorts, Script", help_text)


class NetworkFormatSaveTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.service = build_content_service()

    def create(self, networks, content_format):
        return self.service.create(
            actor_for(self.owner),
            client_id=self.bakery.pk,
            networks=networks,
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title="Teste",
            content_format=content_format,
            version=VersionData(caption="Legenda"),
        )

    def test_a_post_saves_when_the_format_fits_every_network(self):
        self.create(["instagram", "facebook"], ContentFormat.CAROUSEL.value)

    def test_a_post_is_refused_when_one_network_does_not_allow_the_format(self):
        with self.assertRaises(DomainError) as raised:
            self.create(["instagram", "tiktok"], ContentFormat.CAROUSEL.value)

        self.assertIn("TikTok", raised.exception.params["networks"])

    def test_a_new_network_can_be_chosen_on_a_post(self):
        self.create(["whatsapp", "telegram"], ContentFormat.STORY.value)

    def test_a_creative_sees_the_same_rule(self):
        creative = make_membership(self.agency, Role.CREATIVE, username="criativa-formatos")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=creative)
        with self.assertRaises(DomainError):
            self.service.create(
                actor_for(creative),
                client_id=self.bakery.pk,
                networks=["youtube"],
                assignee_ids=[creative.user_id],
                planned_for=PLANNED_FOR,
                title="Teste",
                content_format=ContentFormat.FEED.value,
                version=VersionData(caption="Legenda"),
            )
