"""Contract signed and declined leads, grouped by the month of their outcome (CRM outcomes; Igor, 2026-12-28).

The months sit inside the board's own columns (D-165). A month's leads load only when the month is opened.
The outcome date is the lead's last move into its stage, or its creation date when it was made in that stage.
"""

import datetime

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.core.testing import make_membership, make_organization, make_owner
from apps.crm.models import Lead, LeadMove, LeadStage
from apps.crm.outcomes import outcome_months, parse_month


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


class OutcomeMonthsOfAStageTests(LeadOutcomeTestBase):
    def months(self, stage):
        return [(month.year, month.month) for month in outcome_months(self.agency, stage)]

    def test_months_follow_the_last_move_into_the_stage_newest_first_and_per_stage(self):
        self.lead("Ana", LeadStage.CLOSED.value, moved_on=at(2026, 11))
        self.lead("Bruno", LeadStage.DECLINED.value, moved_on=at(2026, 10))
        self.lead("Carla", LeadStage.CLOSED.value, moved_on=at(2026, 12, 20))
        self.lead("Caio", LeadStage.CLOSED.value, moved_on=at(2026, 12, 2))

        self.assertEqual(self.months(LeadStage.CLOSED.value), [(2026, 12), (2026, 11)])
        self.assertEqual(self.months(LeadStage.DECLINED.value), [(2026, 10)])

    def test_a_lead_that_moved_out_and_back_uses_the_latest_move_into_the_stage(self):
        lead = self.lead("Ana", LeadStage.CLOSED.value, moved_on=at(2026, 10))
        LeadMove.objects.create(
            organization_id=self.agency.pk, lead=lead, from_stage=LeadStage.HOT.value,
            to_stage=LeadStage.CLOSED.value, moved_by=self.owner.user,
        )

        today = timezone.localdate()
        self.assertEqual(self.months(LeadStage.CLOSED.value), [(today.year, today.month)])

    def test_a_lead_created_in_the_stage_uses_its_creation_date(self):
        self.lead("Dani", LeadStage.DECLINED.value)

        today = timezone.localdate()
        self.assertEqual(self.months(LeadStage.DECLINED.value), [(today.year, today.month)])

    def test_other_organizations_are_not_listed(self):
        Lead.objects.create(organization=make_organization("Outra"), name="Estranha", stage=LeadStage.CLOSED.value)

        self.assertEqual(self.months(LeadStage.CLOSED.value), [])

    def test_parse_month_accepts_only_year_and_month(self):
        self.assertEqual(parse_month("2026-12"), (2026, 12))
        self.assertIsNone(parse_month("2026-13"))
        self.assertIsNone(parse_month("dezembro"))


class OutcomeBoardTests(LeadOutcomeTestBase):
    """D-165: the months live inside the Contract signed and Declined columns, with no counter and no lead loaded."""

    def column(self, html, stage):
        start = html.index(f'data-stage="{stage}"')
        return html[start:html.index("</section>", start)]

    def test_the_month_is_inside_its_own_column_with_no_count_and_no_lead(self):
        self.lead("Ana Silva", LeadStage.CLOSED.value, moved_on=at(2026, 12))

        html = self.client.get(reverse("lead_board")).content.decode()

        closed = self.column(html, "closed")
        self.assertIn("December 2026", closed)
        self.assertIn(reverse("lead_outcome_month", args=["closed", "2026-12"]), closed)
        self.assertNotIn("column-count", closed)
        self.assertNotIn("Ana Silva", html)
        self.assertNotIn("December 2026", self.column(html, "declined"))

    def test_the_other_columns_keep_their_cards_and_counter(self):
        self.lead("Hugo", LeadStage.HOT.value)

        hot = self.column(self.client.get(reverse("lead_board")).content.decode(), "hot")

        self.assertIn("Hugo", hot)
        self.assertIn('<small class="column-count">1</small>', hot)


class OutcomeMonthTests(LeadOutcomeTestBase):
    def get(self, stage, month, **extra):
        return self.client.get(reverse("lead_outcome_month", args=[stage, month]), **extra)

    def test_a_fetch_gets_only_the_cards_of_that_stage_and_month(self):
        self.lead("Ana Silva", LeadStage.CLOSED.value, moved_on=at(2026, 12))
        self.lead("Bruno Lima", LeadStage.CLOSED.value, moved_on=at(2026, 11))
        self.lead("Caio Reis", LeadStage.DECLINED.value, moved_on=at(2026, 12))

        response = self.get("closed", "2026-12", HTTP_X_REQUESTED_WITH="fetch")

        self.assertContains(response, "Ana Silva")
        self.assertNotContains(response, "<html")
        self.assertNotContains(response, "Bruno Lima")
        self.assertNotContains(response, "Caio Reis")

    def test_a_signed_lead_can_still_become_a_client_and_move_from_its_month(self):
        lead = self.lead("Ana Silva", LeadStage.CLOSED.value, moved_on=at(2026, 12))

        response = self.get("closed", "2026-12", HTTP_X_REQUESTED_WITH="fetch")

        self.assertContains(response, reverse("lead_convert", args=[lead.pk]))
        self.assertContains(response, reverse("lead_stage", args=[lead.pk]))

    def test_a_page_request_gets_the_full_page(self):
        self.lead("Ana Silva", LeadStage.CLOSED.value, moved_on=at(2026, 12))

        response = self.get("closed", "2026-12")

        self.assertContains(response, "Ana Silva")
        self.assertContains(response, "<html")

    def test_a_month_with_no_leads_says_so(self):
        self.assertContains(self.get("declined", "2020-01", HTTP_X_REQUESTED_WITH="fetch"), "No leads in this month.")

    def test_a_bad_month_or_a_stage_that_is_not_an_outcome_is_not_found(self):
        self.assertEqual(self.get("closed", "2026-13").status_code, 404)
        self.assertEqual(self.get("hot", "2026-12").status_code, 404)

    def test_a_person_without_crm_access_is_forbidden(self):
        creative = make_membership(self.agency, Role.CREATIVE)
        self.client.force_login(creative.user)

        self.assertEqual(self.get("closed", "2026-12").status_code, 403)
