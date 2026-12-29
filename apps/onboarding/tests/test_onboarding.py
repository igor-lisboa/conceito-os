"""Onboarding and offboarding checklists (DLV-062; ONB-011 to ONB-017; G-23; D-75, D-81, D-82)."""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import ClientAccess
from apps.clients.services import create_client
from apps.core.exceptions import DomainError, Forbidden
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner
from apps.onboarding import services
from apps.onboarding.models import Checklist, ChecklistArea, ChecklistKind, ChecklistStep


def audit_actions(organization):
    return list(AuditEvent.objects.filter(organization=organization).values_list("action", flat=True))


class OnboardingBase(TestCase):
    def setUp(self):
        self.agency = make_organization("Agência Sol")
        self.owner = make_owner(self.agency)
        self.client_record = create_client(self.owner, name="Clínica Sorriso")
        self.checklist = Checklist.objects.get(client=self.client_record, kind=ChecklistKind.ONBOARDING.value)
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="gerente")
        ClientAccess.objects.create(
            organization=self.agency, client=self.client_record, membership=self.manager
        )
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")

    def step(self, title):
        return ChecklistStep.objects.get(checklist=self.checklist, title=title)


class DefaultStepsTests(OnboardingBase):
    def test_a_new_client_starts_its_onboarding_with_the_default_steps_in_four_areas(self):
        # ONB-017, ONB-013: the default list is seeded at creation
        counts = {
            area.value: self.checklist.steps.filter(area=area.value).count() for area in ChecklistArea
        }
        self.assertEqual(
            counts,
            {"administrative": 3, "financial": 3, "client_service": 4, "operational": 3},
        )
        self.assertEqual(self.checklist.steps.count(), 13)
        self.assertTrue(all(step.is_default for step in self.checklist.steps.all()))
        self.assertIn("client.created", audit_actions(self.agency))
        self.assertIn("onboarding.started", audit_actions(self.agency))

    def test_the_offboarding_has_its_own_default_steps(self):
        services.start_checklist(self.owner, self.client_record, ChecklistKind.OFFBOARDING.value)

        offboarding = Checklist.objects.get(client=self.client_record, kind=ChecklistKind.OFFBOARDING.value)
        counts = {area.value: offboarding.steps.filter(area=area.value).count() for area in ChecklistArea}
        self.assertEqual(counts, {"administrative": 2, "financial": 2, "client_service": 2, "operational": 3})

    def test_a_checklist_of_each_kind_starts_only_once(self):
        with self.assertRaisesMessage(DomainError, "This checklist has already started."):
            services.start_checklist(self.owner, self.client_record, ChecklistKind.ONBOARDING.value)


class ProgressTests(OnboardingBase):
    def test_an_empty_checklist_shows_no_percentage(self):
        result = services.progress([])

        self.assertIsNone(result["percent"])
        self.assertEqual((result["done"], result["total"]), (0, 0))

    def test_the_percentage_is_rounded_down_with_no_off_by_one(self):
        steps = list(self.checklist.steps.all())  # 13 steps
        services.tick_step(self.owner, steps[0].pk, done=True)
        services.tick_step(self.owner, steps[1].pk, done=True)

        result = services.progress(list(self.checklist.steps.all()))

        self.assertEqual((result["done"], result["total"]), (2, 13))
        self.assertEqual(result["percent"], 15)  # 2 * 100 // 13

    def test_the_counters_per_area_count_only_that_area(self):
        services.tick_step(self.owner, self.step("Contract signed").pk, done=True)

        view = services.checklist_view(self.checklist)
        administrative = next(area for area in view["areas"] if area["value"] == "administrative")
        financial = next(area for area in view["areas"] if area["value"] == "financial")
        self.assertEqual((administrative["counter"]["done"], administrative["counter"]["total"]), (1, 3))
        self.assertEqual((financial["counter"]["done"], financial["counter"]["total"]), (0, 3))


class HiddenStepTests(OnboardingBase):
    def test_hiding_a_default_step_is_audited_and_leaves_the_count(self):
        services.set_hidden(self.owner, self.step("Kickoff meeting").pk, hidden=True)

        result = services.progress(list(self.checklist.steps.all()))
        self.assertEqual(result["total"], 12)
        self.assertIn("onboarding.step_hidden", audit_actions(self.agency))

    def test_a_hidden_step_can_be_shown_again_and_that_is_audited(self):
        step = self.step("Kickoff meeting")
        services.set_hidden(self.owner, step.pk, hidden=True)
        services.set_hidden(self.owner, step.pk, hidden=False)

        self.assertEqual(services.progress(list(self.checklist.steps.all()))["total"], 13)
        self.assertIn("onboarding.step_shown", audit_actions(self.agency))

    def test_hiding_on_one_client_does_not_change_another_client(self):
        other = create_client(self.owner, name="Padaria Pão")
        other_checklist = Checklist.objects.get(client=other, kind=ChecklistKind.ONBOARDING.value)
        services.set_hidden(self.owner, self.step("Kickoff meeting").pk, hidden=True)

        self.assertEqual(services.progress(list(other_checklist.steps.all()))["total"], 13)

    def test_a_hidden_step_cannot_be_ticked_until_it_is_shown(self):
        step = self.step("Kickoff meeting")
        services.set_hidden(self.owner, step.pk, hidden=True)

        with self.assertRaisesMessage(DomainError, "Show the step before changing it."):
            services.tick_step(self.owner, step.pk, done=True)

    def test_a_default_step_is_not_deleted_only_hidden(self):
        with self.assertRaisesMessage(DomainError, "A default step is hidden, not deleted."):
            services.delete_step(self.owner, self.step("Kickoff meeting").pk)


class CustomStepTests(OnboardingBase):
    def test_a_custom_step_is_added_in_any_area_and_belongs_to_one_client_only(self):
        step = services.add_step(self.owner, self.checklist.pk, "financial", "Cobrança do primeiro mês")

        self.assertEqual(step.area, "financial")
        self.assertFalse(step.is_default)
        other = create_client(self.owner, name="Padaria Pão")
        other_checklist = Checklist.objects.get(client=other, kind=ChecklistKind.ONBOARDING.value)
        self.assertFalse(other_checklist.steps.filter(title="Cobrança do primeiro mês").exists())
        self.assertIn("onboarding.step_added", audit_actions(self.agency))

    def test_a_custom_step_can_be_deleted_and_that_is_audited(self):
        step = services.add_step(self.owner, self.checklist.pk, "operational", "Foto do time")

        services.delete_step(self.owner, step.pk)

        self.assertFalse(ChecklistStep.objects.filter(pk=step.pk).exists())
        self.assertTrue(ChecklistStep.all_objects.filter(pk=step.pk).exists())  # soft delete (DAT-007)
        self.assertIn("onboarding.step_deleted", audit_actions(self.agency))

    def test_a_step_needs_a_name_and_a_known_area(self):
        with self.assertRaisesMessage(DomainError, "Enter a name for the step."):
            services.add_step(self.owner, self.checklist.pk, "operational", "   ")
        with self.assertRaisesMessage(DomainError, "Unknown area."):
            services.add_step(self.owner, self.checklist.pk, "marketing", "Algo")


class TickAndNoteTests(OnboardingBase):
    def test_ticking_records_who_and_when_and_is_audited(self):
        step = self.step("Briefing received")

        services.tick_step(self.owner, step.pk, done=True)

        step.refresh_from_db()
        self.assertEqual(step.done_by, self.owner.user)
        self.assertIsNotNone(step.done_at)
        self.assertIn("onboarding.step_ticked", audit_actions(self.agency))

    def test_unticking_clears_who_and_when_and_is_audited(self):
        step = self.step("Briefing received")
        services.tick_step(self.owner, step.pk, done=True)

        services.tick_step(self.owner, step.pk, done=False)

        step.refresh_from_db()
        self.assertIsNone(step.done_at)
        self.assertIsNone(step.done_by)
        self.assertIn("onboarding.step_unticked", audit_actions(self.agency))

    def test_a_tick_that_changes_nothing_is_not_audited_again(self):
        step = self.step("Briefing received")
        services.tick_step(self.owner, step.pk, done=True)
        count = AuditEvent.objects.filter(action="onboarding.step_ticked").count()

        services.tick_step(self.owner, step.pk, done=True)

        self.assertEqual(AuditEvent.objects.filter(action="onboarding.step_ticked").count(), count)

    def test_a_note_is_saved_and_audited_without_its_text(self):
        step = self.step("Briefing received")

        services.save_note(self.owner, step.pk, "Enviado por e-mail, falta a logo.")

        step.refresh_from_db()
        self.assertEqual(step.note, "Enviado por e-mail, falta a logo.")
        event = AuditEvent.objects.get(action="onboarding.note_changed")
        self.assertNotIn("logo", str(event.metadata))

    def test_a_note_longer_than_the_limit_is_refused(self):
        with self.assertRaisesMessage(DomainError, "The note is too long."):
            services.save_note(self.owner, self.step("Briefing received").pk, "x" * 1001)


class PermissionTests(OnboardingBase):
    def test_the_owner_and_the_account_manager_with_the_client_can_manage(self):
        self.assertTrue(services.can_manage(self.owner, self.client_record))
        self.assertTrue(services.can_manage(self.manager, self.client_record))

    def test_a_creative_cannot_tick_and_gets_403(self):
        self.client.force_login(self.creative.user)
        ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=self.creative)

        response = self.client.post(
            reverse("onboarding_step_tick", args=[self.step("Briefing received").pk]), {"done": "1"}
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(self.step("Briefing received").done_at)

    def test_an_account_manager_without_the_client_cannot_see_it_and_gets_404(self):
        other_client = create_client(self.owner, name="Padaria Pão")
        other_checklist = Checklist.objects.get(client=other_client, kind=ChecklistKind.ONBOARDING.value)
        step = other_checklist.steps.first()
        self.client.force_login(self.manager.user)

        response = self.client.post(reverse("onboarding_step_tick", args=[step.pk]), {"done": "1"})

        self.assertEqual(response.status_code, 404)
        self.assertIsNone(ChecklistStep.objects.get(pk=step.pk).done_at)

    def test_a_step_of_another_organization_is_not_found(self):
        other_agency = make_organization("Outra Agência")
        outsider = make_owner(other_agency)
        self.client.force_login(outsider.user)

        response = self.client.post(
            reverse("onboarding_step_tick", args=[self.step("Briefing received").pk]), {"done": "1"}
        )

        self.assertEqual(response.status_code, 404)

    def test_only_the_owner_starts_offboarding(self):
        with self.assertRaisesMessage(Forbidden, "No permission: start_offboarding"):
            services.start_checklist(self.manager, self.client_record, ChecklistKind.OFFBOARDING.value)

    def test_the_account_manager_can_start_the_onboarding_of_a_client_that_has_none(self):
        Checklist.objects.filter(client=self.client_record).delete()

        services.start_checklist(self.manager, self.client_record, ChecklistKind.ONBOARDING.value)

        self.assertTrue(Checklist.objects.filter(client=self.client_record, kind="onboarding").exists())


class PageTests(OnboardingBase):
    def test_the_page_without_a_client_shows_the_empty_state(self):
        create_client(self.owner, name="Outra marca")  # with only one client, that client opens (D-173)
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("onboarding"))

        self.assertContains(response, "Choose a client to see its checklist.")

    def test_the_page_lists_only_visible_clients(self):
        create_client(self.owner, name="Padaria Pão")
        self.client.force_login(self.manager.user)

        response = self.client.get(reverse("onboarding"))

        self.assertContains(response, "Clínica Sorriso")
        self.assertNotContains(response, "Padaria Pão")

    def test_a_client_outside_the_scope_or_a_bad_id_is_not_found(self):
        self.client.force_login(self.creative.user)
        other = create_client(self.owner, name="Padaria Pão")

        self.assertEqual(self.client.get(reverse("onboarding"), {"client": str(other.pk)}).status_code, 404)
        self.assertEqual(self.client.get(reverse("onboarding"), {"client": "not-an-id"}).status_code, 404)

    def test_the_page_shows_progress_and_the_four_areas(self):
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("onboarding"), {"client": str(self.client_record.pk)})

        self.assertContains(response, "Administrative")
        self.assertContains(response, "Financial")
        self.assertContains(response, "Client service")
        self.assertContains(response, "Operational")
        self.assertContains(response, "0 of 13 steps")

    def test_the_page_has_no_password_field(self):
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("onboarding"), {"client": str(self.client_record.pk)})

        self.assertNotContains(response, 'type="password"')  # ONB-007, SEC-014

    def test_a_creative_sees_the_checklist_without_the_controls(self):
        self.client.force_login(self.creative.user)
        ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=self.creative)

        response = self.client.get(reverse("onboarding"), {"client": str(self.client_record.pk)})

        self.assertContains(response, "Briefing received")
        self.assertNotContains(response, reverse("onboarding_step_tick", args=[self.step("Briefing received").pk]))

    def test_the_offboarding_toggle_shows_the_start_button_to_the_owner_only(self):
        self.client.force_login(self.manager.user)

        response = self.client.get(
            reverse("onboarding"), {"client": str(self.client_record.pk), "kind": "offboarding"}
        )

        self.assertContains(response, "Only the owner can start the offboarding.")

    def test_the_owner_ticks_a_step_through_the_page(self):
        self.client.force_login(self.owner.user)
        step = self.step("Briefing received")

        response = self.client.post(reverse("onboarding_step_tick", args=[step.pk]), {"done": "1"})

        self.assertRedirects(
            response,
            f"{reverse('onboarding')}?client={self.client_record.pk}&kind=onboarding",
            fetch_redirect_response=False,
        )
        step.refresh_from_db()
        self.assertIsNotNone(step.done_at)

    def test_the_add_step_form_adds_a_custom_step_to_this_client(self):
        self.client.force_login(self.owner.user)

        self.client.post(
            reverse("onboarding_step_add", args=[self.checklist.pk]),
            {"area": "operational", "title": "Reunião de pauta"},
        )

        self.assertTrue(self.checklist.steps.filter(title="Reunião de pauta", area="operational").exists())

    def test_the_start_form_starts_a_checklist_for_a_client_with_none(self):
        Checklist.objects.filter(client=self.client_record).delete()
        self.client.force_login(self.owner.user)

        response = self.client.post(
            reverse("onboarding_start"), {"client": str(self.client_record.pk), "kind": "onboarding"}
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(Checklist.objects.filter(client=self.client_record, kind="onboarding").exists())
