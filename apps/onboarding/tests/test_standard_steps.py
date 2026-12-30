"""The agency's own standard steps (DLV-202; ONB-006, ONB-019; D-199)."""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.services import create_client
from apps.core.exceptions import DomainError, Forbidden, NotFound
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner
from apps.onboarding import standard_steps
from apps.onboarding.models import Checklist, StandardStep


class StandardStepsBase(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)

    def titles(self, client):
        return list(Checklist.objects.get(client=client, kind="onboarding").steps.values_list("title", flat=True))

    def row(self, title, kind="onboarding"):
        standard_steps.areas_for_editing(self.owner, kind)
        return StandardStep.objects.get(organization=self.agency, kind=kind, standard_title=title)


class NewChecklistTests(StandardStepsBase):
    def test_without_changes_a_new_client_gets_the_thirteen_steps_in_the_same_order(self):
        before = self.titles(create_client(self.owner, name="Padaria"))
        standard_steps.areas_for_editing(self.owner, "onboarding")  # opening the page changes nothing

        self.assertEqual(len(before), 13)
        self.assertEqual(self.titles(create_client(self.owner, name="Clínica")), before)

    def test_changes_reach_new_clients_and_never_the_checklists_that_started(self):
        old = create_client(self.owner, name="Padaria")
        standard_steps.add(self.owner, "onboarding", "financial", "Pedir a nota fiscal")
        standard_steps.rename(self.owner, self.row("Kickoff meeting").pk, "Reunião de boas-vindas")
        standard_steps.remove(self.owner, self.row("WhatsApp group created").pk)

        new = self.titles(create_client(self.owner, name="Clínica"))

        self.assertEqual(len(new), 13)
        self.assertIn("Pedir a nota fiscal", new)
        self.assertIn("Reunião de boas-vindas", new)
        self.assertNotIn("WhatsApp group created", new)
        self.assertIn("WhatsApp group created", self.titles(old))
        self.assertNotIn("Pedir a nota fiscal", self.titles(old))

    def test_the_order_of_the_list_is_the_order_of_the_checklist(self):
        standard_steps.move(self.owner, self.row("Briefing received").pk, up=True)

        self.assertEqual(
            self.titles(create_client(self.owner, name="Padaria"))[:2], ["Briefing received", "Contract signed"]
        )

    def test_the_first_step_of_an_area_does_not_move_up(self):
        standard_steps.move(self.owner, self.row("Kickoff meeting").pk, up=True)

        self.assertEqual(self.row("Kickoff meeting").area, "client_service")
        self.assertEqual(len(self.titles(create_client(self.owner, name="Padaria"))), 13)

    def test_an_emptied_list_stays_empty_and_can_be_restored(self):
        for area in standard_steps.areas_for_editing(self.owner, "onboarding"):
            for item in area["steps"]:
                standard_steps.remove(self.owner, item["step"].pk)
        self.assertEqual(self.titles(create_client(self.owner, name="Padaria")), [])

        standard_steps.restore(self.owner, "onboarding")

        self.assertEqual(len(self.titles(create_client(self.owner, name="Clínica"))), 13)

    def test_restore_keeps_new_names_and_own_steps_and_says_when_nothing_is_missing(self):
        standard_steps.rename(self.owner, self.row("Kickoff meeting").pk, "Boas-vindas")
        with self.assertRaisesMessage(DomainError, "No standard step is missing."):
            standard_steps.restore(self.owner, "onboarding")

    def test_the_two_lists_and_two_agencies_are_apart(self):
        other = make_owner(make_organization("Outra"))
        standard_steps.add(self.owner, "offboarding", "financial", "Devolver o depósito")

        self.assertNotIn("Devolver o depósito", self.titles(create_client(self.owner, name="Padaria")))
        self.assertEqual(len(self.titles(create_client(other, name="Bar"))), 13)


class RulesTests(StandardStepsBase):
    def test_a_change_is_audited_without_the_text(self):
        standard_steps.add(self.owner, "onboarding", "financial", "Segredo do cliente")

        event = AuditEvent.objects.get(action=standard_steps.LIST_CHANGED)
        self.assertEqual(event.metadata, {"kind": "onboarding", "change": "added"})

    def test_an_unchanged_name_keeps_the_translated_step(self):
        row = standard_steps.rename(self.owner, self.row("Kickoff meeting").pk, "Kickoff meeting")

        self.assertEqual(row.name, "")
        self.assertFalse(AuditEvent.objects.filter(action=standard_steps.LIST_CHANGED).exists())

    def test_an_empty_name_and_an_unknown_area_are_refused(self):
        for area, title in (("financial", "  "), ("financial", "x" * 201), ("kitchen", "Café")):
            with self.subTest(area=area), self.assertRaises(DomainError):
                standard_steps.add(self.owner, "onboarding", area, title)

    def test_another_agencys_step_is_not_found(self):
        stranger = make_owner(make_organization("Outra"))
        with self.assertRaises(NotFound):
            standard_steps.remove(stranger, self.row("Kickoff meeting").pk)

    def test_only_the_owner_reads_or_changes_the_list(self):
        manager = make_membership(self.agency, Role.ACCOUNT_MANAGER)
        with self.assertRaises(Forbidden):
            standard_steps.areas_for_editing(manager, "onboarding")
        with self.assertRaises(Forbidden):
            standard_steps.add(manager, "onboarding", "financial", "Passo")


class PageTests(StandardStepsBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.owner.user)

    def test_the_page_lists_the_steps_and_a_post_changes_them(self):
        self.assertContains(self.client.get(reverse("onboarding_standard")), "Kickoff meeting")

        response = self.client.post(
            reverse("onboarding_standard_change"),
            {"kind": "offboarding", "action": "add", "area": "operational", "title": "Apagar os rascunhos"},
            follow=True,
        )

        self.assertRedirects(response, f"{reverse('onboarding_standard')}?kind=offboarding")
        self.assertContains(response, "Apagar os rascunhos")

    def test_opening_the_page_twice_writes_the_list_once(self):
        for _ in range(2):
            self.client.get(reverse("onboarding_standard"))
        self.assertEqual(StandardStep.objects.count(), 13)

    def test_a_wrong_kind_action_or_step_is_not_found(self):
        url = reverse("onboarding_standard_change")
        self.assertEqual(self.client.get(reverse("onboarding_standard"), {"kind": "x"}).status_code, 404)
        for data in ({"kind": "x"}, {"kind": "onboarding", "action": "burn"},
                     {"kind": "onboarding", "action": "remove", "step": "12"}):
            with self.subTest(data=data):
                self.assertEqual(self.client.post(url, data).status_code, 404)
