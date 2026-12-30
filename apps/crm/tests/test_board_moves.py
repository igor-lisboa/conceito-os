"""The CRM board: six columns, drag and keyboard moves, the move log and the opt-out flag
(DLV-060; CRM-001, CRM-007, CRM-014 to CRM-017; D-74, G-22)."""

import importlib

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.core.testing import make_membership, make_organization, make_owner
from apps.crm.models import Lead, LeadMove, LeadStage


class BoardTestBase(TestCase):
    def setUp(self):
        self.agency = make_organization("Agência Sol")
        self.owner = make_owner(self.agency)
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")
        self.lead = Lead.objects.create(organization=self.agency, name="Clínica Sorriso")
        self.client.force_login(self.owner.user)

    def stage_url(self, lead=None):
        return reverse("lead_stage", args=[(lead or self.lead).pk])

    def move(self, stage, lead=None, **extra):
        return self.client.post(self.stage_url(lead), {"stage": stage}, **extra)


class BoardColumnTests(BoardTestBase):
    def test_the_board_has_the_six_columns_in_order(self):
        response = self.client.get(reverse("lead_board"))

        labels = [str(column["title"]) for column in response.context["columns"]]
        self.assertEqual(labels, ["To contact", "Cold", "Warm", "Hot", "Contract signed", "Declined"])

    def test_each_column_counts_its_leads_and_an_empty_one_says_no_prospects(self):
        Lead.objects.create(organization=self.agency, name="Outra", stage=LeadStage.COLD.value)
        response = self.client.get(reverse("lead_board"))

        self.assertContains(response, "No prospects")
        cold = next(column["leads"] for column in response.context["columns"] if column["stage"] == LeadStage.COLD)
        self.assertEqual(len(cold), 1)

    def test_the_board_marks_the_cards_as_draggable_and_loads_the_script(self):
        response = self.client.get(reverse("lead_board"))

        self.assertContains(response, f'data-move-url="{self.stage_url()}"')
        self.assertContains(response, 'draggable="true"')
        self.assertContains(response, "js/lead-board.js")

    def test_the_old_stage_names_are_gone(self):
        self.assertNotIn("new", LeadStage.values())
        self.assertNotIn("won", LeadStage.values())


class MoveLogTests(BoardTestBase):
    # EVT-006
    def test_a_move_is_logged_with_who_from_and_to(self):
        self.move(LeadStage.WARM.value)

        self.lead.refresh_from_db()
        self.assertEqual(self.lead.stage, LeadStage.WARM.value)
        move = LeadMove.objects.get(lead=self.lead)
        self.assertEqual((move.from_stage, move.to_stage, move.moved_by), ("to_contact", "warm", self.owner.user))
        self.assertIsNotNone(move.moved_at)

    def test_a_move_to_the_same_column_is_not_logged(self):
        self.move(LeadStage.TO_CONTACT.value)

        self.assertFalse(LeadMove.objects.exists())

    def test_a_backward_move_is_allowed_and_logged(self):
        self.lead.stage = LeadStage.HOT.value
        self.lead.save()

        self.move(LeadStage.COLD.value)

        self.assertEqual(LeadMove.objects.get(lead=self.lead).to_stage, "cold")

    def test_the_drag_request_gets_json_and_the_move_is_logged(self):
        response = self.move(LeadStage.HOT.value, HTTP_X_REQUESTED_WITH="fetch")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["stage"], "hot")
        self.assertTrue(LeadMove.objects.filter(lead=self.lead, to_stage="hot").exists())

    def test_an_unknown_stage_is_refused_and_logs_nothing(self):
        response = self.move("nowhere", HTTP_X_REQUESTED_WITH="fetch")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["message"], "Unknown stage.")
        self.assertFalse(LeadMove.objects.exists())

    def test_the_form_move_without_script_still_moves_and_redirects(self):
        response = self.move(LeadStage.CLOSED.value)

        self.assertRedirects(response, reverse("lead_board"))
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.stage, "closed")

    def test_an_edit_that_changes_the_stage_is_logged_as_a_move(self):
        self.client.post(reverse("lead_edit", args=[self.lead.pk]), {
            "name": "Clínica Sorriso", "fit": "medium", "owner": self.owner.pk,
            "lookup_date": "2026-12-01", "source": "other", "stage": "declined", "contact": "", "next_action": "",
            "notes": "", "decline_reason": "Preço",
        })

        self.assertEqual(LeadMove.objects.get(lead=self.lead).to_stage, "declined")

    def test_an_edit_that_keeps_the_stage_logs_nothing(self):
        self.client.post(reverse("lead_edit", args=[self.lead.pk]), {
            "name": "Clínica Sorriso Novo", "fit": "medium", "owner": self.owner.pk,
            "lookup_date": "2026-12-01", "source": "other", "stage": "to_contact", "contact": "",
            "next_action": "", "notes": "",
        })

        self.assertFalse(LeadMove.objects.exists())

    def test_the_detail_page_shows_the_moves_newest_first(self):
        self.move(LeadStage.COLD.value)
        self.move(LeadStage.WARM.value)

        response = self.client.get(reverse("lead_detail", args=[self.lead.pk]))

        moves = list(response.context["moves"])
        self.assertEqual([move.to_stage for move in moves], ["warm", "cold"])
        self.assertContains(response, "Move history")


class MovePermissionTests(BoardTestBase):
    def test_a_person_without_the_crm_permission_cannot_move_a_lead(self):
        self.client.force_login(self.creative.user)

        response = self.move(LeadStage.HOT.value)

        self.assertEqual(response.status_code, 403)
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.stage, LeadStage.TO_CONTACT.value)
        self.assertFalse(LeadMove.objects.exists())

    def test_another_organizations_lead_is_not_found(self):
        other = make_owner(make_organization("Outra agência"))
        self.client.force_login(other.user)

        self.assertEqual(self.move(LeadStage.HOT.value).status_code, 404)
        self.assertFalse(LeadMove.objects.exists())

    def test_an_anonymized_lead_cannot_be_moved(self):
        self.lead.anonymized_at = timezone.now()
        self.lead.save()

        response = self.move(LeadStage.HOT.value, HTTP_X_REQUESTED_WITH="fetch")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["message"], "An anonymized lead cannot be moved.")
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.stage, LeadStage.TO_CONTACT.value)
        self.assertFalse(LeadMove.objects.exists())


class OptOutTests(BoardTestBase):
    def test_an_opted_out_lead_shows_a_badge_on_its_card(self):
        self.lead.opted_out_at = timezone.now()
        self.lead.save()

        response = self.client.get(reverse("lead_board"))

        self.assertContains(response, "Opted out")

    def test_the_lead_form_records_the_opt_out_time_and_undoing_clears_it(self):
        self.client.post(reverse("lead_edit", args=[self.lead.pk]), {
            "name": "Clínica Sorriso", "fit": "medium", "owner": self.owner.pk,
            "lookup_date": "2026-12-01", "source": "other", "stage": "to_contact", "contact": "",
            "next_action": "", "notes": "", "opted_out": "on",
        })
        self.lead.refresh_from_db()
        first = self.lead.opted_out_at
        self.assertIsNotNone(first)

        self.client.post(reverse("lead_edit", args=[self.lead.pk]), {
            "name": "Clínica Sorriso", "fit": "medium", "owner": self.owner.pk,
            "lookup_date": "2026-12-01", "source": "other", "stage": "to_contact", "contact": "",
            "next_action": "", "notes": "", "opted_out": "on",
        })
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.opted_out_at, first)  # keeps the first time

        self.client.post(reverse("lead_edit", args=[self.lead.pk]), {
            "name": "Clínica Sorriso", "fit": "medium", "owner": self.owner.pk,
            "lookup_date": "2026-12-01", "source": "other", "stage": "to_contact", "contact": "",
            "next_action": "", "notes": "",
        })
        self.lead.refresh_from_db()
        self.assertFalse(self.lead.opted_out)

    def test_moving_an_opted_out_lead_still_works(self):
        self.lead.opted_out_at = timezone.now()
        self.lead.save()

        self.move(LeadStage.COLD.value)

        self.lead.refresh_from_db()
        self.assertEqual(self.lead.stage, "cold")


class StageMigrationTests(TestCase):
    def test_the_five_old_stages_map_to_the_six_columns(self):
        migration = importlib.import_module("apps.crm.migrations.0003_lead_six_stages")

        self.assertEqual(migration.FORWARD, {
            "new": "to_contact", "contacted": "cold", "meeting": "warm", "won": "closed", "lost": "declined",
        })
        self.assertNotIn("hot", migration.FORWARD.values())
