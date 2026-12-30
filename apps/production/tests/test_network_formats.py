"""Formats per network (PRO-046, PRO-047, PRO-056, D-135, DLV-221).

Each network of a post has one format or more, all allowed on that network (D-170). The table is in the domain
(ALLOWED_FORMATS).
"""

from django.test import SimpleTestCase, TestCase

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.actors import actor_for
from apps.core.exceptions import DomainError
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.composition import build_content_service
from apps.production.domain.content import ALLOWED_FORMATS, ContentFormat, Network, VersionData, check_network_formats
from apps.production.models import ContentItem, formats_as_text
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

    def test_the_text_says_which_network_each_format_belongs_to(self):
        text = formats_as_text({"instagram": ["static", "reels"], "facebook": ["static"]})
        self.assertEqual(text, "Instagram: Static, Reels · Facebook: Static")


class NetworkFormatSaveTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.service = build_content_service()

    def create(self, networks, content_format="", network_formats=None):
        return self.service.create(
            actor_for(self.owner),
            client_id=self.bakery.pk,
            networks=networks,
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title="Teste",
            content_format=content_format,
            network_formats=network_formats,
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

    # DAT-021, VIS-001
    def test_each_network_keeps_its_own_formats(self):
        formats = {"instagram": ["reels", "static"], "facebook": ["story"]}
        item = ContentItem.objects.get(pk=self.create(["facebook", "instagram"], network_formats=formats))

        self.assertEqual(item.formats_by_network, {"instagram": ["static", "reels"], "facebook": ["story"]})
        self.assertEqual(item.versions.get().formats_by_network, item.formats_by_network)
        self.assertEqual(item.content_format, "static")

    def test_a_network_without_a_format_is_refused_by_name(self):
        with self.assertRaises(DomainError) as raised:
            self.create(["facebook", "instagram"], network_formats={"instagram": ["static"]})

        self.assertEqual(raised.exception.params["networks"], "Facebook")

    def test_a_format_of_another_network_is_refused(self):
        with self.assertRaises(DomainError):
            self.create(["youtube"], network_formats={"youtube": ["story"]})

    def test_a_text_change_keeps_the_formats_of_each_network(self):
        formats = {"instagram": ["static", "reels"], "facebook": ["story"]}
        content_id = self.create(["instagram", "facebook"], network_formats=formats)

        self.service.add_version(actor_for(self.owner), content_id, VersionData(caption="Outra legenda"))

        item = ContentItem.objects.get(pk=content_id)
        self.assertEqual(item.formats_by_network, formats)
        self.assertEqual(item.versions.last().formats_by_network, formats)

    def test_a_post_from_before_has_its_one_format_on_every_network(self):
        content_id = self.create(["instagram", "facebook"], ContentFormat.CAROUSEL.value)
        ContentItem.objects.filter(pk=content_id).update(network_formats={})

        item = ContentItem.objects.get(pk=content_id)
        self.assertEqual(item.formats_by_network, {"instagram": ["carousel"], "facebook": ["carousel"]})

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
