"""The post form lists the formats under the network they belong to (PRO-047, PRO-056, D-170).

Every network's list is on the page, so the form works without JavaScript; the page script shows only the chosen ones.
"""

from django.test import TestCase
from django.urls import reverse

from apps.clients.models import Campaign, Client
from apps.core.testing import make_organization, make_owner
from apps.production.domain.content import ALLOWED_FORMATS, Network
from apps.production.models import ContentItem


class FormatGroupsTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.client.force_login(self.owner.user)

    def post(self, **changes):
        return self.client.post(reverse("content_create"), {
            "client": self.bakery.pk, "title": "Lançamento", "planned_for": "2027-01-20T12:00",
            "assignees": [self.owner.user.pk], "networks": ["instagram", "facebook"],
            "formats": ["instagram:static", "instagram:reels", "facebook:story"], **changes,
        })

    def test_each_network_offers_only_its_own_formats(self):
        groups = self.client.get(reverse("content_create")).context["form"].format_groups()

        self.assertEqual([group["code"] for group in groups], [network.value for network in Network])
        for group in groups:
            allowed = {f"{group['code']}:{item.value}" for item in ALLOWED_FORMATS[Network(group["code"])]}
            self.assertEqual({item["value"] for item in group["formats"]}, allowed)

    def test_several_formats_are_saved_for_each_network_and_shown_with_its_name(self):
        self.post()

        item = ContentItem.objects.get(title="Lançamento")
        self.assertEqual(item.formats_by_network, {"instagram": ["static", "reels"], "facebook": ["story"]})
        page = self.client.get(reverse("content_detail", args=[item.pk]))
        self.assertContains(page, "Instagram: Static, Reels · Facebook: Story")

    def test_a_chosen_network_without_a_format_is_named_and_the_choices_stay(self):
        response = self.post(formats=["instagram:reels"])

        self.assertContains(response, "Choose at least one format for: Facebook.")
        self.assertRegex(response.content.decode(), r'value="instagram:reels"\s+checked')
        self.assertFalse(ContentItem.objects.exists())

    def test_formats_of_a_network_that_was_not_chosen_are_ignored(self):
        self.post(networks=["instagram"])

        self.assertEqual(ContentItem.objects.get().formats_by_network, {"instagram": ["static", "reels"]})

    def test_a_format_the_network_does_not_have_is_refused(self):
        response = self.post(networks=["youtube"], formats=["youtube:story"])

        self.assertIn("formats", response.context["form"].errors)
        self.assertFalse(ContentItem.objects.exists())

    def test_the_edit_page_opens_with_the_saved_formats(self):
        self.post()

        html = self.client.get(reverse("content_edit", args=[ContentItem.objects.get().pk])).content.decode()

        for value in ("instagram:static", "instagram:reels", "facebook:story"):
            self.assertRegex(html, rf'value="{value}"\s+checked')
        self.assertNotRegex(html, r'value="facebook:static"\s+checked')

    def test_the_client_and_campaign_come_filled_from_the_page_the_person_came_from(self):
        campaign = Campaign.objects.create(organization=self.agency, client=self.bakery, name="Verão")
        other = Client.objects.create(organization=make_organization("Outra"), name="De fora")
        url = reverse("content_create")

        form = self.client.get(url, {"client": self.bakery.pk, "campaign": campaign.pk}).context["form"]
        self.assertEqual((form["client"].value(), form["campaign"].value()), (self.bakery.pk, campaign.pk))
        for wrong in (other.pk, "x"):
            self.assertIsNone(self.client.get(url, {"client": wrong}).context["form"]["client"].value())
