"""Monthly report with manual metrics (TD-01 manual part, MET-002, MET-003: missing shows as N/D)."""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.testing import add_client_contact, make_membership, make_organization, make_owner
from apps.core.timezones import company_today
from apps.reports.models import MetricEntry


class MonthlyReportTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER)
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.manager)

    def enter(self, user, **data):
        self.client.force_login(user)
        payload = {
            "client": self.bakery.pk,
            "platform": "instagram",
            "metric": "reach",
            "month": "2026-10",
            "value": "1500",
        }
        payload.update(data)
        return self.client.post(reverse("metric_entry"), payload)

    def test_entered_values_appear_and_missing_ones_show_as_nd(self):
        self.enter(self.owner.user)
        response = self.client.get(reverse("report"), {"client": self.bakery.pk, "month": "2026-10"})

        rows = {(row["platform"], row["metric"]): row for row in response.context["rows"]}
        self.assertEqual(rows[("Instagram", "Reach")]["value"], 1500)
        self.assertFalse(rows[("Instagram", "Reach")]["missing"])
        self.assertEqual(rows[("Instagram", "Saves")]["value"], "N/D")
        self.assertTrue(rows[("Instagram", "Saves")]["missing"])

    def test_each_value_shows_its_source_and_the_day_it_was_entered(self):
        """MET-002: source and timestamp are shown with each value; missing rows show N/D for both."""
        self.enter(self.owner.user)
        response = self.client.get(reverse("report"), {"client": self.bakery.pk, "month": "2026-10"})

        rows = {(row["platform"], row["metric"]): row for row in response.context["rows"]}
        entry = MetricEntry.objects.get(client=self.bakery)
        self.assertEqual(rows[("Instagram", "Reach")]["source"], "Manual entry")
        self.assertEqual(rows[("Instagram", "Reach")]["entered"], entry.updated_at.date())
        self.assertEqual(rows[("Instagram", "Saves")]["source"], "N/D")
        self.assertEqual(rows[("Instagram", "Saves")]["entered"], "N/D")
        self.assertContains(response, "Manual entry")

    def test_entering_the_same_month_updates_the_value(self):
        self.enter(self.owner.user, value="1500")
        self.enter(self.owner.user, value="1800")

        self.assertEqual(MetricEntry.objects.filter(client=self.bakery).count(), 1)
        self.assertEqual(MetricEntry.objects.get(client=self.bakery).value, 1800)

    def test_the_entry_records_source_manual_and_who_entered_it(self):
        self.enter(self.manager.user)
        entry = MetricEntry.objects.get(client=self.bakery)
        self.assertEqual(entry.source, "manual")
        self.assertEqual(entry.created_by, self.manager.user)

    def test_a_month_that_is_not_in_the_format_is_refused(self):
        response = self.enter(self.owner.user, month="outubro")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(MetricEntry.objects.exists())

    def test_a_negative_value_is_refused(self):
        self.enter(self.owner.user, value="-5")
        self.assertFalse(MetricEntry.objects.exists())

    def test_a_client_user_cannot_enter_values(self):
        portal_user = make_membership(self.agency, Role.CLIENT)
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=portal_user)
        self.enter(portal_user.user)
        self.assertFalse(MetricEntry.objects.exists())

    def test_a_client_outside_the_user_scope_is_not_offered(self):
        other_client = Client.objects.create(organization=self.agency, name="Clínica")
        self.client.force_login(self.manager.user)
        response = self.client.get(reverse("report"), {"client": other_client.pk, "month": "2026-10"})
        # MET-011: no fallback to another client; the person is told to choose a visible one.
        self.assertIsNone(response.context["client"])
        self.assertTrue(response.context["client_error"])
        self.assertEqual(response.context["rows"], [])


class ReportFilterFirstTests(TestCase):
    """MET-011 (answer 7B, 2026-12-28): the report opens empty and shows nothing until the person presses Show."""

    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.client.force_login(self.owner.user)

    def test_a_person_with_one_client_opens_the_report_on_it(self):
        # D-173: with only one client there is nothing to choose.
        self.assertEqual(self.client.get(reverse("report")).context["client"], self.bakery)

    def test_the_report_opens_empty_until_the_person_presses_show(self):
        Client.objects.create(organization=self.agency, name="Loja")
        response = self.client.get(reverse("report"))
        self.assertContains(response, "Choose a client and a month, then press Show")
        self.assertFalse(response.context["submitted"])
        self.assertIsNone(response.context["client"])
        self.assertIsNone(response.context["month"])
        self.assertEqual(response.context["rows"], [])

    def test_the_client_is_required_when_the_form_is_submitted(self):
        response = self.client.get(reverse("report"), {"client": "", "month": "2026-10"})
        self.assertTrue(response.context["client_error"])
        self.assertContains(response, "Choose a client to see the report.")
        self.assertEqual(response.context["rows"], [])

    def test_the_month_defaults_to_this_month_once_a_client_is_chosen(self):
        response = self.client.get(reverse("report"), {"client": self.bakery.pk, "month": ""})
        self.assertEqual(response.context["client"], self.bakery)
        self.assertEqual(response.context["month"], company_today(self.agency).replace(day=1))
        self.assertEqual(len(response.context["rows"]), 7)  # every expected metric, N/D when missing


class MetricLanguageTests(TestCase):
    """The metric names follow the language of the page, for the team and for the client (UI language rule)."""

    def test_metric_names_are_translated_on_the_report_and_in_the_portal(self):
        agency = make_organization()
        bakery = Client.objects.create(organization=agency, name="Padaria")
        contact = add_client_contact(agency, bakery)

        self.client.force_login(make_owner(agency).user)
        report = self.client.get(
            reverse("report"), {"client": bakery.pk, "month": "2026-11"}, HTTP_ACCEPT_LANGUAGE="pt-br"
        )
        self.client.force_login(contact.user)
        results = self.client.get(reverse("portal_results"), HTTP_ACCEPT_LANGUAGE="pt-br")

        for page in (report, results):
            self.assertContains(page, "Alcance")
            self.assertNotContains(page, "Reach")
