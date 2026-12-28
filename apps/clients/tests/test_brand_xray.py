"""The brand X-ray page and its action plan (DLV-023).

Requirement IDs: CLI-020 (one page per client, client selector, empty state), CLI-021 (action plan,
one click cycle, inline add and delete), CLI-022 (briefing carried over, no text lost), CLI-023
(team sees it, editing needs the briefing permission, client people forbidden), CLI-024 (audited),
D-78 and G-27.
"""

import importlib

from django.apps import apps as django_apps
from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import BrandXray, Client, ClientAccess, ClientBriefing, XrayActionItem
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner


class BrandXrayTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client_record = Client.objects.create(organization=self.agency, name="Padaria")
        self.client.force_login(self.owner.user)

    def page(self, client_record=None):
        pk = (client_record or self.client_record).pk
        return reverse("brand_xray") + f"?client={pk}"

    def test_without_a_client_the_page_goes_to_the_client_list(self):
        # Igor, 2026-12-28: Brand X-ray opens from a client's page only, so there is no client picker here.
        response = self.client.get(reverse("brand_xray"))

        self.assertRedirects(response, reverse("client_list"))

    def test_the_page_lists_the_five_cards(self):
        response = self.client.get(self.page())

        for label in ("Diagnosis", "Persona", "Competition analysis", "Objective", "Tone of voice"):
            self.assertContains(response, label)

    def test_the_cards_are_saved_and_audited(self):
        self.client.post(self.page(), {"client": str(self.client_record.pk), "diagnosis": "Bairro novo"})

        xray = BrandXray.objects.get(client=self.client_record)
        self.assertEqual(xray.diagnosis, "Bairro novo")
        event = AuditEvent.objects.get(action="brand_xray.updated")
        self.assertEqual(event.metadata["changes"]["diagnosis"], {"from": "", "to": "Bairro novo"})

    def test_another_organizations_client_is_not_found(self):
        other = make_organization("Outra")
        foreign = Client.objects.create(organization=other, name="Estranha")

        self.assertEqual(self.client.get(self.page(foreign)).status_code, 404)

    def test_an_account_manager_sees_only_assigned_clients_in_the_selector(self):
        manager = make_membership(self.agency, Role.ACCOUNT_MANAGER)
        ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=manager)
        hidden = Client.objects.create(organization=self.agency, name="Oculta")
        self.client.force_login(manager.user)

        self.assertEqual(self.client.get(self.page(hidden)).status_code, 404)
        self.assertEqual(self.client.get(self.page()).status_code, 200)

    def test_a_client_person_is_forbidden(self):
        contact = make_membership(self.agency, Role.CLIENT)
        ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=contact)
        self.client.force_login(contact.user)

        self.assertEqual(self.client.get(self.page()).status_code, 403)

    def test_a_freelancer_sees_the_page_but_cannot_save_it(self):
        freelancer = make_membership(self.agency, Role.FREELANCER)
        ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=freelancer)
        self.client.force_login(freelancer.user)

        self.assertEqual(self.client.get(self.page()).status_code, 200)
        self.assertEqual(
            self.client.post(self.page(), {"client": str(self.client_record.pk), "diagnosis": "x"}).status_code, 403
        )

    def test_the_menu_does_not_list_brand_xray_but_the_client_page_links_to_it(self):
        # Igor, 2026-12-28: Brand X-ray is opened per client, not from the menu.
        self.assertNotContains(self.client.get(reverse("home")), reverse("brand_xray"))
        self.assertContains(
            self.client.get(reverse("client_detail", args=[self.client_record.pk])),
            reverse("brand_xray") + f"?client={self.client_record.pk}",
        )


class ActionPlanTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client_record = Client.objects.create(organization=self.agency, name="Padaria")
        self.client.force_login(self.owner.user)

    def add(self, text):
        return self.client.post(reverse("xray_item_add"), {"client": str(self.client_record.pk), "text": text})

    def test_an_action_is_added_as_to_do_and_audited(self):
        self.add("Publicar três vezes por semana")

        item = XrayActionItem.objects.get()
        self.assertEqual(item.status, "todo")
        self.assertTrue(AuditEvent.objects.filter(action="brand_xray.item_added").exists())

    def test_an_empty_or_too_long_action_is_refused(self):
        self.add("   ")
        self.add("x" * 201)

        self.assertFalse(XrayActionItem.objects.exists())

    def test_one_click_moves_to_in_progress_then_done_then_back(self):
        self.add("Rever a identidade")
        item = XrayActionItem.objects.get()
        cycle = reverse("xray_item_cycle", args=[item.pk])

        statuses = []
        for _ in range(3):
            self.client.post(cycle)
            item.refresh_from_db()
            statuses.append(item.status)

        self.assertEqual(statuses, ["in_progress", "done", "todo"])
        moves = AuditEvent.objects.filter(action="brand_xray.item_moved").order_by("created_at")
        self.assertEqual(moves[0].metadata, {"from": "todo", "to": "in_progress"})

    def test_a_done_item_is_struck_through(self):
        self.add("Entregar o relatório")
        item = XrayActionItem.objects.get()
        item.status = "done"
        item.save()

        response = self.client.get(reverse("brand_xray") + f"?client={self.client_record.pk}")

        self.assertContains(response, "is-done")

    def test_an_action_can_be_deleted_and_the_deletion_is_audited(self):
        self.add("Antiga")
        item = XrayActionItem.objects.get()

        self.client.post(reverse("xray_item_delete", args=[item.pk]))

        self.assertFalse(XrayActionItem.objects.exists())
        event = AuditEvent.objects.get(action="brand_xray.item_deleted")
        self.assertEqual(event.metadata, {"text": "Antiga"})

    def test_another_organizations_action_is_not_found(self):
        other = make_organization("Outra")
        foreign_client = Client.objects.create(organization=other, name="Estranha")
        foreign = BrandXray.objects.create(organization=other, client=foreign_client)
        item = XrayActionItem.objects.create(organization=other, xray=foreign, text="Alheia")

        self.assertEqual(self.client.post(reverse("xray_item_cycle", args=[item.pk])).status_code, 404)


class BriefingCarriedOverTests(TestCase):
    """CLI-022: the migration copies every briefing field into the X-ray; no text is lost."""

    def test_the_migration_maps_every_briefing_field(self):
        migration = importlib.import_module("apps.clients.migrations.0009_brand_xray")
        agency = make_organization()
        client_record = Client.objects.create(organization=agency, name="Padaria")
        ClientBriefing.objects.create(
            organization=agency,
            client=client_record,
            objective="Vender mais",
            audience="Famílias",
            competitors="Mercado da esquina",
            tone_of_voice="Calmo",
            notes="Bairro antigo",
        )

        migration.copy_briefings_to_xray(django_apps, None)

        xray = BrandXray.objects.get(client=client_record)
        self.assertEqual(
            (xray.objective, xray.persona, xray.competition, xray.tone_of_voice, xray.diagnosis),
            ("Vender mais", "Famílias", "Mercado da esquina", "Calmo", "Bairro antigo"),
        )
        self.assertTrue(ClientBriefing.objects.filter(client=client_record).exists())
