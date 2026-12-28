"""The three tabs of the client record (DLV-021): General, Social networks and Administrative.

Requirement IDs: CLI-014 (tabs save on their own), CLI-016 (networks, no passwords), CLI-017 (owner-only
Administrative tab, active switch archives), CLI-005 (archive keeps data), SEC-014 (no secrets).
"""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess, ClientNetworkHandle
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner


class ClientRecordTabsTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.account_manager = make_membership(self.agency, Role.ACCOUNT_MANAGER)
        ClientAccess.objects.create(
            organization=self.agency,
            client=Client.objects.create(organization=self.agency, name="Padaria"),
            membership=self.account_manager,
        )
        self.client_record = Client.objects.get(organization=self.agency, name="Padaria")
        self.client.force_login(self.owner.user)

    def networks(self, **data):
        return self.client.post(reverse("client_edit_networks", args=[self.client_record.pk]), data)

    def admin(self, **data):
        payload = {
            "active": "on",
            "plan": "",
            "monthly_fee": "",
            "starts_on": "",
            "contract_months": "",
            "due_day": "",
            "contract": "",
            "admin_notes": "",
        }
        payload.update(data)
        return self.client.post(reverse("client_edit_admin", args=[self.client_record.pk]), payload)

    # CLI-016: social networks

    def test_a_checked_network_saves_its_handle_without_the_at_sign(self):
        response = self.networks(instagram_enabled="on", instagram_handle="@padariaboa")

        self.assertRedirects(response, reverse("client_detail", args=[self.client_record.pk]))
        row = ClientNetworkHandle.objects.get(client=self.client_record, network="instagram")
        self.assertEqual((row.enabled, row.handle), (True, "padariaboa"))

    def test_a_checked_network_without_a_handle_is_refused(self):
        response = self.networks(tiktok_enabled="on", tiktok_handle="")

        self.assertEqual(response.status_code, 200)
        self.assertFalse(ClientNetworkHandle.objects.filter(client=self.client_record, network="tiktok").exists())

    def test_a_handle_with_spaces_is_refused(self):
        self.networks(facebook_enabled="on", facebook_handle="padaria boa")

        self.assertFalse(ClientNetworkHandle.objects.filter(client=self.client_record, network="facebook").exists())

    def test_unchecking_a_network_keeps_its_handle_but_disables_it(self):
        self.networks(linkedin_enabled="on", linkedin_handle="padaria")
        self.networks(linkedin_handle="padaria")

        row = ClientNetworkHandle.objects.get(client=self.client_record, network="linkedin")
        self.assertFalse(row.enabled)

    def test_the_networks_tab_has_no_password_field(self):
        response = self.client.get(reverse("client_edit_networks", args=[self.client_record.pk]))

        self.assertNotContains(response, "password", status_code=200, html=False)

    def test_a_change_to_networks_is_audited(self):
        self.networks(youtube_enabled="on", youtube_handle="padariaboa")

        event = AuditEvent.objects.get(action="client.network_handles_updated")
        self.assertEqual(event.metadata["changes"]["youtube"]["to"], {"enabled": True, "handle": "padariaboa"})

    def test_saving_networks_does_not_change_the_general_fields(self):
        self.networks(instagram_enabled="on", instagram_handle="padaria")

        self.client_record.refresh_from_db()
        self.assertEqual(self.client_record.name, "Padaria")

    # CLI-014: each tab saves on its own

    def test_saving_general_does_not_touch_the_networks(self):
        self.networks(instagram_enabled="on", instagram_handle="padaria")

        self.client.post(
            reverse("client_edit", args=[self.client_record.pk]),
            {"name": "Padaria Nova", "client_approval_required": ""},
        )

        self.assertTrue(ClientNetworkHandle.objects.get(client=self.client_record, network="instagram").enabled)

    # CLI-017: Administrative tab, owner only

    def test_the_owner_saves_the_administrative_fields(self):
        response = self.admin(
            plan="Mensal",
            monthly_fee="1500.50",
            contract_months="12",
            due_day="10",
            contract="https://example.com/contrato",
            admin_notes="Pagamento por Pix",
        )

        self.assertRedirects(response, reverse("client_detail", args=[self.client_record.pk]))
        self.client_record.refresh_from_db()
        self.assertEqual(str(self.client_record.monthly_fee), "1500.50")
        self.assertEqual(
            (self.client_record.plan, self.client_record.contract_months, self.client_record.due_day),
            ("Mensal", 12, 10),
        )

    def test_the_due_day_must_be_a_day_of_the_month(self):
        self.admin(due_day="32")

        self.client_record.refresh_from_db()
        self.assertIsNone(self.client_record.due_day)

    def test_a_negative_fee_is_refused(self):
        self.admin(monthly_fee="-5")

        self.client_record.refresh_from_db()
        self.assertIsNone(self.client_record.monthly_fee)

    def test_the_administrative_changes_are_audited(self):
        self.admin(plan="Mensal")

        event = AuditEvent.objects.get(action="client.administrative_updated")
        self.assertEqual(event.metadata["changes"]["plan"], {"from": "", "to": "Mensal"})

    def test_an_account_manager_cannot_open_the_administrative_tab(self):
        self.client.force_login(self.account_manager.user)

        self.assertEqual(self.client.get(reverse("client_edit_admin", args=[self.client_record.pk])).status_code, 403)

    def test_an_account_manager_cannot_save_the_administrative_tab(self):
        self.client.force_login(self.account_manager.user)

        self.admin(plan="Hack")

        self.client_record.refresh_from_db()
        self.assertEqual(self.client_record.plan, "")

    def test_the_tab_bar_hides_the_administrative_tab_from_account_managers(self):
        self.client.force_login(self.account_manager.user)

        response = self.client.get(reverse("client_edit", args=[self.client_record.pk]))

        self.assertNotContains(response, reverse("client_edit_admin", args=[self.client_record.pk]))
        self.assertContains(response, reverse("client_edit_networks", args=[self.client_record.pk]))

    def test_the_tabs_use_the_same_segmented_control_as_finance(self):
        # Igor, 2026-12-28: the client record tabs follow the tab pattern of the other pages.
        response = self.client.get(reverse("client_edit", args=[self.client_record.pk]))

        self.assertContains(response, 'class="segmented"')
        self.assertNotContains(response, "client-tabs")

    def test_the_owner_sees_the_administrative_tab(self):
        response = self.client.get(reverse("client_edit", args=[self.client_record.pk]))

        self.assertContains(response, reverse("client_edit_admin", args=[self.client_record.pk]))

    def test_a_creative_cannot_open_the_networks_tab(self):
        creative = make_membership(self.agency, Role.CREATIVE)
        self.client.force_login(creative.user)

        url = reverse("client_edit_networks", args=[self.client_record.pk])
        self.assertEqual(self.client.get(url).status_code, 403)

    # CLI-017 and CLI-005: the active switch archives and restores; nothing is deleted

    def test_switching_off_archives_the_client_and_keeps_it(self):
        self.admin(active="")

        self.client_record.refresh_from_db()
        self.assertIsNotNone(self.client_record.archived_at)
        self.assertTrue(Client.objects.filter(pk=self.client_record.pk).exists())

    def test_an_archived_client_can_be_switched_back_on_from_the_administrative_tab(self):
        self.admin(active="")

        response = self.admin(active="on")

        self.assertRedirects(response, reverse("client_detail", args=[self.client_record.pk]))
        self.client_record.refresh_from_db()
        self.assertIsNone(self.client_record.archived_at)
        self.assertTrue(AuditEvent.objects.filter(action="client.restored").exists())

    def test_the_administrative_tab_of_an_archived_client_still_opens(self):
        self.admin(active="")

        response = self.client.get(reverse("client_edit_admin", args=[self.client_record.pk]))

        self.assertEqual(response.status_code, 200)

    # Scope: another organization's client is not found

    def test_a_client_of_another_organization_is_not_found_on_any_tab(self):
        other = make_organization("Outra")
        foreign = Client.objects.create(organization=other, name="Estranha")
        self.assertEqual(self.client.get(reverse("client_edit_networks", args=[foreign.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("client_edit_admin", args=[foreign.pk])).status_code, 404)


class ClientGeneralCompanyDataTests(TestCase):
    """CLI-015: the General tab holds the company data."""

    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client_record = Client.objects.create(organization=self.agency, name="Padaria")
        self.client.force_login(self.owner.user)

    def test_the_company_data_is_saved_and_audited(self):
        self.client.post(
            reverse("client_edit", args=[self.client_record.pk]),
            {
                "name": "Padaria",
                "company_name": "Padaria Boa Ltda",
                "legal_name": "Padaria Boa Comércio de Pães Ltda",
                "cnpj": "12.345.678/0001-90",
                "address": "Rua das Flores, 10",
                "postal_code": "01310-100",
                "client_approval_required": "on",
                "approval_mode": "any",
            },
        )

        self.client_record.refresh_from_db()
        self.assertEqual(self.client_record.cnpj, "12.345.678/0001-90")
        self.assertEqual(self.client_record.postal_code, "01310-100")
        self.assertIn("cnpj", AuditEvent.objects.get(action="client.updated").metadata["changes"])


class ClientCardNetworksTests(TestCase):
    """CLI-013: the client card shows the networks the client is on (DLV-020)."""

    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client_record = Client.objects.create(organization=self.agency, name="Padaria")
        ClientNetworkHandle.objects.create(
            organization=self.agency, client=self.client_record, network="instagram", handle="padaria", enabled=True
        )
        ClientNetworkHandle.objects.create(
            organization=self.agency, client=self.client_record, network="tiktok", handle="padaria", enabled=False
        )
        self.client.force_login(self.owner.user)

    def test_the_card_shows_enabled_networks_only(self):
        response = self.client.get(reverse("client_list"))

        self.assertContains(response, 'client-network">Instagram<')
        self.assertNotContains(response, "TikTok")
