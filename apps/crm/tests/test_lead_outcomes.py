"""Contract signed and declined leads, grouped by the month of their outcome (CRM outcomes; Igor, 2026-12-28).

The board shows one row per month with the counts. A month's leads load only when the month is opened.
The outcome date is the lead's last move into its stage, or its creation date when it was made in that stage.
"""

import datetime

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.core.testing import make_membership, make_organization, make_owner
from apps.crm.models import Lead, LeadMove, LeadStage
from apps.crm.outcomes import month_groups, parse_month


def at(year, month, day=10):
    return timezone.make_aware(datetime.datetime(year, month, day, 12, 0))


class LeadOutcomeTestBase(TestCase):
    def setUp(self):
        self.agency = make_organization("Agência Sol")
        self.owner = make_owner(self.agency)
        self.client.force_login(self.owner.user)

    def lead(self, name, stage, moved_on=None):
        lead = Lead.objects.create(organization=self.agency, name=name, stage=stage)
        if moved_on is not None:
            move = LeadMove.objects.create(
                organization_id=self.agency.pk, lead=lead, from_stage=LeadStage.HOT.value, to_stage=stage,
                moved_by=self.owner.user,
            )
            LeadMove.objects.filter(pk=move.pk).update(moved_at=moved_on)
        return lead


class MonthGroupTests(LeadOutcomeTestBase):
    def test_leads_are_grouped_by_the_month_of_their_last_move_into_the_stage(self):
        self.lead("Ana", LeadStage.CLOSED.value, moved_on=at(2026, 11))
        self.lead("Bruno", LeadStage.DECLINED.value, moved_on=at(2026, 12))
        self.lead("Carla", LeadStage.CLOSED.value, moved_on=at(2026, 12, 20))

        groups = month_groups(self.agency)

        counts = {(g["month"].year, g["month"].month): (g["signed"], g["declined"]) for g in groups}
        self.assertEqual(counts, {(2026, 11): (1, 0), (2026, 12): (1, 1)})

    def test_a_lead_that_moved_out_and_back_uses_the_latest_move_into_the_stage(self):
        lead = self.lead("Ana", LeadStage.CLOSED.value, moved_on=at(2026, 10))
        LeadMove.objects.create(
            organization_id=self.agency.pk, lead=lead, from_stage=LeadStage.CLOSED.value,
            to_stage=LeadStage.HOT.value, moved_by=self.owner.user,
        )
        LeadMove.objects.create(
            organization_id=self.agency.pk, lead=lead, from_stage=LeadStage.HOT.value,
            to_stage=LeadStage.CLOSED.value, moved_by=self.owner.user,
        )

        groups = month_groups(self.agency)

        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["signed"], 1)

    def test_a_lead_created_in_the_stage_uses_its_creation_date(self):
        self.lead("Dani", LeadStage.DECLINED.value)

        groups = month_groups(self.agency)

        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["declined"], 1)
        self.assertEqual(groups[0]["month"].date(), timezone.localdate().replace(day=1))

    def test_other_columns_and_other_organizations_are_not_counted(self):
        self.lead("Ana", LeadStage.HOT.value, moved_on=at(2026, 12))
        other = make_organization("Outra")
        Lead.objects.create(organization=other, name="Estranha", stage=LeadStage.CLOSED.value)

        self.assertEqual(month_groups(self.agency), [])

    def test_parse_month_accepts_only_year_and_month(self):
        self.assertEqual(parse_month("2026-12"), (2026, 12))
        self.assertIsNone(parse_month("2026-13"))
        self.assertIsNone(parse_month("dezembro"))


class OutcomeBoardTests(LeadOutcomeTestBase):
    def test_the_board_lists_months_with_counts_and_no_lead_rows(self):
        self.lead("Ana Silva", LeadStage.CLOSED.value, moved_on=at(2026, 12))

        response = self.client.get(reverse("lead_board"))

        self.assertContains(response, 'class="outcome-month"')
        self.assertContains(response, "1 signed")
        self.assertContains(response, reverse("lead_outcome_month", args=["2026-12"]))
        # The lead appears in the board's own column, but the outcome section has no list of its own yet.
        self.assertContains(response, 'class="outcome-list" data-error=')
        self.assertIn('<div class="outcome-list" data-error=', response.content.decode())

    def test_an_empty_board_says_no_outcome_yet(self):
        response = self.client.get(reverse("lead_board"))

        self.assertContains(response, "No lead has signed a contract or declined yet.")


class OutcomeMonthTests(LeadOutcomeTestBase):
    def test_a_fetch_gets_only_the_leads_of_that_month(self):
        self.lead("Ana Silva", LeadStage.CLOSED.value, moved_on=at(2026, 12))
        self.lead("Bruno Lima", LeadStage.DECLINED.value, moved_on=at(2026, 11))

        response = self.client.get(
            reverse("lead_outcome_month", args=["2026-12"]), HTTP_X_REQUESTED_WITH="fetch"
        )

        self.assertContains(response, "Ana Silva")
        self.assertNotContains(response, "<html")
        self.assertNotContains(response, "Bruno Lima")

    def test_a_page_request_gets_the_full_page(self):
        self.lead("Ana Silva", LeadStage.CLOSED.value, moved_on=at(2026, 12))

        response = self.client.get(reverse("lead_outcome_month", args=["2026-12"]))

        self.assertContains(response, "Ana Silva")
        self.assertContains(response, "<html")

    def test_a_month_with_no_leads_says_so(self):
        response = self.client.get(
            reverse("lead_outcome_month", args=["2020-01"]), HTTP_X_REQUESTED_WITH="fetch"
        )

        self.assertContains(response, "No leads in this month.")

    def test_a_bad_month_is_not_found(self):
        self.assertEqual(self.client.get(reverse("lead_outcome_month", args=["2026-13"])).status_code, 404)

    def test_a_person_without_crm_access_is_forbidden(self):
        creative = make_membership(self.agency, Role.CREATIVE)
        self.client.force_login(creative.user)

        self.assertEqual(self.client.get(reverse("lead_outcome_month", args=["2026-12"])).status_code, 403)
