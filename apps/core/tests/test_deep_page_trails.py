"""Deep pages have a breadcrumb trail whose last item is the current page (UXC-27, UXC-28, DLV-225).

Each trail link opens the page it names; the current page has no link.
"""

from django.test import TestCase
from django.urls import reverse

from apps.clients.models import Client, ClientAccess
from apps.core.testing import make_organization, make_owner
from apps.production.models import ContentItem


class DeepPageTrailTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client_record = Client.objects.create(organization=self.agency, name="Padaria")
        ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=self.owner)
        self.piece = ContentItem.objects.create(
            organization=self.agency, client=self.client_record, title="Post", content_format="static",
        )
        self.client.force_login(self.owner.user)

    def assert_trail(self, url_name, args=(), current=None):
        response = self.client.get(reverse(url_name, args=args))
        self.assertEqual(response.status_code, 200, url_name)
        trail = response.context["breadcrumbs"]
        self.assertGreaterEqual(len(trail), 2, url_name)
        self.assertIsNone(trail[-1]["url"], url_name)
        self.assertTrue(all(item["url"] for item in trail[:-1]), url_name)
        if current:
            self.assertEqual(str(trail[-1]["label"]), current, url_name)
        return trail

    def test_client_create_goes_back_to_the_clients(self):
        trail = self.assert_trail("client_create", current="New client")

        self.assertEqual(trail[0]["url"], reverse("client_list"))

    def test_brand_xray_goes_back_to_the_clients(self):
        # Brand X-ray opens from a client (Igor, 2026-12-28), so the trail is checked with the client chosen.
        url = reverse("brand_xray") + f"?client={self.client_record.pk}"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        trail = response.context["breadcrumbs"]
        self.assertEqual(str(trail[-1]["label"]), "Brand X-ray")
        self.assertEqual(trail[0]["url"], reverse("client_list"))

    def test_client_tabs_go_back_to_the_client(self):
        for url_name, label in (("client_edit_networks", "Social networks"), ("client_edit_admin", "Administrative")):
            trail = self.assert_trail(url_name, args=[self.client_record.pk], current=label)
            self.assertEqual(trail[1]["url"], reverse("client_detail", args=[self.client_record.pk]))

    def test_library_link_goes_back_to_the_client(self):
        trail = self.assert_trail("client_asset_create", args=[self.client_record.pk], current="New library link")
        self.assertEqual(trail[1]["url"], reverse("client_detail", args=[self.client_record.pk]))

    def test_client_chat_goes_back_to_the_client(self):
        self.assert_trail("client_chat", args=[self.client_record.pk], current="Chat")

    def test_content_create_goes_back_to_the_content_list(self):
        self.assert_trail("content_create", current="New content")

    def test_content_compare_goes_back_to_the_piece(self):
        trail = self.assert_trail("content_compare", args=[self.piece.pk], current="Compare versions")
        self.assertEqual(trail[1]["url"], reverse("content_detail", args=[self.piece.pk]))

    def test_lead_create_and_proposal_create_go_back_to_the_crm(self):
        self.assert_trail("lead_create", current="New lead")
        trail = self.assert_trail("proposal_create", current="New proposal")
        self.assertEqual(trail[1]["url"], reverse("proposal_list"))

    def test_task_create_goes_back_to_the_agenda(self):
        self.assert_trail("task_create", current="New task")

    def test_team_invite_goes_back_to_the_team(self):
        trail = self.assert_trail("team_invite", current="Invite")
        self.assertEqual(trail[0]["url"], reverse("team_list"))

    def test_finance_categories_go_back_to_finance(self):
        trail = self.assert_trail("finance_categories", current="Categories")
        self.assertEqual(trail[0]["url"], reverse("finance_entries"))
