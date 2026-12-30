"""Client portal sections: calendar, results, files and contact (TD-26)."""

from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.clients.models import BrandAsset, Client, ClientAccess
from apps.core.testing import add_client_contact, make_membership, make_organization, make_owner
from apps.finance.entries import create_entry
from apps.finance.models import FinanceCategory
from apps.production.tests.test_comments_and_planning import ContentFixtureMixin
from apps.reports.models import MetricEntry


class PortalSectionsTests(ContentFixtureMixin, TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.clinic = Client.objects.create(organization=self.agency, name="Clínica")
        self.portal_user = make_membership(self.agency, Role.CLIENT)
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.portal_user)
        add_client_contact(self.agency, self.clinic)
        self.client.force_login(self.portal_user.user)

    def test_calendar_shows_only_the_clients_scheduled_pieces(self):
        when = timezone.now() + timedelta(days=2)
        self.make_piece(self.bakery, self.owner, title="Da padaria", scheduled_in=when)
        self.make_piece(self.clinic, self.owner, title="Da clínica", scheduled_in=when)

        response = self.client.get(reverse("portal_calendar"))

        self.assertContains(response, "Da padaria")
        self.assertNotContains(response, "Da clínica")

    # VIS-007
    def test_results_show_entered_values_and_nd_for_the_rest(self):
        month = timezone.localdate().replace(day=1)
        MetricEntry.objects.create(
            organization=self.agency, client=self.bakery, platform="instagram", metric="reach",
            month=month, value=4200,
        )
        response = self.client.get(reverse("portal_results"))

        blocks = {block["client"].name: block["rows"] for block in response.context["blocks"]}
        self.assertEqual(blocks.keys(), {"Padaria"})
        reach = next(row for row in blocks["Padaria"] if row["metric"] == "Reach")
        self.assertEqual(reach["value"], 4200)
        saves = next(row for row in blocks["Padaria"] if row["metric"] == "Saves")
        self.assertEqual(saves["value"], "N/D")

    # MET-009
    def test_results_never_show_another_brand(self):
        MetricEntry.objects.create(
            organization=self.agency, client=self.clinic, platform="instagram", metric="reach",
            month=timezone.localdate().replace(day=1), value=999,
        )
        response = self.client.get(reverse("portal_results"))
        self.assertNotContains(response, "999")

    def test_files_show_only_links_of_the_clients_brands(self):
        BrandAsset.objects.create(organization=self.agency, client=self.bakery, title="Logo da padaria", url="https://drive.example.com/a")
        BrandAsset.objects.create(organization=self.agency, client=self.clinic, title="Logo da clínica", url="https://drive.example.com/b")

        response = self.client.get(reverse("portal_files"))

        self.assertContains(response, "Logo da padaria")
        self.assertNotContains(response, "Logo da clínica")

    # POR-009, FIN-005: money owed never closes the portal by itself.
    def test_a_client_with_an_overdue_fee_still_uses_the_portal(self):
        create_entry(
            self.owner, description="Mensalidade", entry_type="income", amount=Decimal("900"),
            category_pk=FinanceCategory.objects.create(organization=self.agency, name="Fee", type="income").pk,
            due_date=timezone.localdate() - timedelta(days=60), client_pk=self.bakery.pk,
        )

        for page in ("portal_list", "portal_calendar", "portal_results", "portal_files", "portal_contact"):
            with self.subTest(page=page):
                self.assertEqual(self.client.get(reverse(page)).status_code, 200)

    # POR-031: the chat is the way to talk; the agency's own email shows only when it has one.
    def test_contact_page_leads_to_the_chat_and_never_shows_the_platforms_address(self):
        response = self.client.get(reverse("portal_contact"))

        chat = f"general-chat-{self.bakery.pk}"
        self.assertContains(response, f'href="{reverse("portal_list")}#{chat}"')
        self.assertNotContains(response, str(self.clinic.pk))
        self.assertNotContains(response, "mailto:")
        self.assertContains(self.client.get(reverse("portal_list")), f'id="{chat}"')

    def test_contact_page_shows_the_email_of_the_persons_own_agency(self):
        make_organization("Outra")
        type(self.agency).objects.exclude(pk=self.agency.pk).update(contact_email="outra@example.com")
        self.agency.contact_email = "ola@agencia.example.com"
        self.agency.save(update_fields=["contact_email"])

        response = self.client.get(reverse("portal_contact"))

        self.assertContains(response, "mailto:ola@agencia.example.com")
        self.assertNotContains(response, "outra@example.com")

    def test_team_members_cannot_use_the_portal_sections(self):
        creative = make_membership(self.agency, Role.CREATIVE)
        self.client.force_login(creative.user)
        self.assertEqual(self.client.get(reverse("portal_results")).status_code, 403)
