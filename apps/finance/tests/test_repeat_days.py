"""Repeat days (D-156 answers A, B and C; FIN-014) and the finance business-day country (CAL-043, CAL-044)."""

from datetime import date
from decimal import Decimal
from unittest import mock

from django.urls import reverse

from apps.core.exceptions import DomainError
from apps.core.models import AuditEvent
from apps.finance import recurring
from apps.finance.models import RecurringSeries
from apps.holidays.models import Holiday

from .test_entries import EntryBase


class HolidayBase(EntryBase):
    def setUp(self):
        super().setUp()
        patcher = mock.patch("apps.finance.recurring.company_today", return_value=date(2027, 1, 4))
        patcher.start()
        self.addCleanup(patcher.stop)
        for day in (date(2027, 1, 1), date(2028, 1, 1)):
            Holiday.objects.create(country="BR", date=day, name="New Year's Day", source="test")
        Holiday.objects.create(country="BR", date=date(2027, 12, 25), name="Christmas", source="test")


class WeeklyRepeatTests(HolidayBase):
    def test_weekly_repeats_on_the_chosen_weekday(self):
        # 2027-01-04 is a Monday; the chosen day is Wednesday (2). The first Wednesday on or after the due date.
        dates = recurring.occurrence_dates(date(2027, 1, 4), None, "weekly", weekday=2, until=date(2027, 12, 31))

        self.assertEqual(dates[0], date(2027, 1, 6))
        self.assertTrue(all(day.weekday() == 2 for day in dates))
        self.assertTrue(all((later - earlier).days == 7 for earlier, later in zip(dates, dates[1:], strict=False)))
        self.assertEqual(len(dates), 52)
        self.assertEqual(dates[-1], date(2027, 12, 29))

    def test_weekly_needs_a_weekday(self):
        with self.assertRaisesMessage(DomainError, "Choose a day of the week."):
            recurring.occurrence_dates(date(2027, 1, 4), None, "weekly", until=date(2027, 12, 31))


class BusinessDayRepeatTests(HolidayBase):
    def test_monthly_repeats_on_the_nth_business_day_of_the_country(self):
        # 2027-01-01 is a holiday (Friday). January's 5th business day is Jan 8; February's is Feb 5.
        dates = recurring.occurrence_dates(date(2027, 1, 8), None, "monthly", business_day=5, countries=["BR"],
                                           until=date(2028, 1, 31))

        self.assertEqual(dates[0], date(2027, 1, 8))
        self.assertEqual(dates[1], date(2027, 2, 5))
        self.assertEqual(dates[-1], date(2028, 1, 7))
        self.assertEqual(len(dates), 13)

    def test_no_country_counts_monday_to_friday(self):
        # Igor, 2026-12-28: an empty country list is allowed; February 2027's 5th weekday is Friday 5 Feb.
        dates = recurring.occurrence_dates(date(2027, 1, 8), None, "monthly", business_day=5, countries=(),
                                           until=date(2027, 12, 31))

        self.assertEqual(dates[1], date(2027, 2, 5))

    def test_every_two_and_every_four_months(self):
        """FIN-014, D-195."""
        for frequency, months in (("bimonthly", [1, 3, 5, 7, 9, 11]), ("four_monthly", [1, 5, 9])):
            with self.subTest(frequency):
                dates = recurring.occurrence_dates(date(2027, 1, 31), 31, frequency, until=date(2027, 12, 31))
                self.assertEqual([day.month for day in dates], months)
                self.assertEqual(dates[1], date(2027, months[1], 31))

    def test_a_business_day_repeats_on_every_month_based_frequency(self):
        """D-195: before, only a monthly entry could use one."""
        dates = recurring.occurrence_dates(date(2027, 1, 8), None, "bimonthly", business_day=1, countries=(),
                                           until=date(2027, 12, 31))
        self.assertEqual(dates[1:3], [date(2027, 3, 1), date(2027, 5, 3)])

    def test_a_yearly_repeat_has_its_month_and_day(self):
        """D-195: the first such day on or after the due date."""
        cases = [
            (date(2027, 1, 8), {"day_of_month": 20, "month": 11}, date(2027, 11, 20)),
            (date(2027, 12, 1), {"day_of_month": 20, "month": 11}, date(2028, 11, 20)),
            (date(2027, 1, 8), {"day_of_month": 31, "month": 2}, date(2027, 2, 28)),
            (date(2027, 1, 8), {"day_of_month": None, "business_day": 1, "month": 5}, date(2027, 5, 3)),
            (date(2027, 1, 8), {"day_of_month": 8}, date(2027, 1, 8)),
        ]
        for due, rule, expected in cases:
            with self.subTest(due=due, **rule):
                dates = recurring.occurrence_dates(due, frequency="yearly", until=date(2028, 12, 31), **rule)
                self.assertEqual(dates[0], expected)
        with self.assertRaisesMessage(DomainError, "Choose a month of the year."):
            recurring.occurrence_dates(date(2027, 1, 8), 1, "yearly", month=13, until=date(2027, 12, 31))

    def test_creating_a_business_day_series_stores_the_rule_and_its_entries(self):
        self.agency.business_day_countries = ["BR"]
        self.agency.save(update_fields=["business_day_countries"])
        created = recurring.create_recurring(
            self.owner, due_date=date(2027, 1, 8), frequency="monthly", business_day=5,
            description="Aluguel", entry_type="expense", category_pk=self.expense.pk, amount=Decimal("900"),
        )

        series = RecurringSeries.objects.get()
        self.assertEqual(series.business_day, 5)
        self.assertIsNone(series.day_of_month)
        self.assertEqual(len(created), 24)
        self.assertEqual(AuditEvent.objects.get(action="finance.series_created").metadata["rule"], "business_day")

    def test_creating_a_weekly_series_stores_the_weekday(self):
        recurring.create_recurring(
            self.owner, due_date=date(2027, 1, 4), frequency="weekly", weekday=4,
            description="Reunião", entry_type="expense", category_pk=self.expense.pk, amount=Decimal("50"),
        )

        series = RecurringSeries.objects.get()
        self.assertEqual(series.weekday, 4)
        self.assertIsNone(series.day_of_month)


class RepeatFormTests(HolidayBase):
    def post_entry(self, **data):
        self.client.force_login(self.owner.user)
        payload = {
            "description": "Assinatura",
            "entry_type": "expense",
            "category": self.expense.pk,
            "amount": "99,90",
            "due_date": "2027-01-08",
            "status": "pending",
            "repeats": "on",
        }
        payload.update(data)
        return self.client.post(reverse("finance_entry_create"), payload)

    def test_the_form_creates_a_weekly_repeat(self):
        response = self.post_entry(frequency="weekly", repeat_weekday="2")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(RecurringSeries.objects.get().weekday, 2)

    def test_a_weekly_repeat_without_a_day_is_refused_on_the_form(self):
        response = self.post_entry(frequency="weekly")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Choose a day of the week.")
        self.assertFalse(RecurringSeries.objects.exists())

    def test_a_business_day_repeat_without_a_country_counts_weekdays(self):
        response = self.post_entry(frequency="monthly", repeat_on="business_day", repeat_business_day="5")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(RecurringSeries.objects.exists())

    def test_a_business_day_repeat_creates_the_series_once_a_country_is_set(self):
        self.agency.business_day_countries = ["BR"]
        self.agency.save(update_fields=["business_day_countries"])

        response = self.post_entry(frequency="monthly", repeat_on="business_day", repeat_business_day="5")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(RecurringSeries.objects.get().business_day, 5)

    def test_the_form_creates_a_yearly_repeat_on_a_business_day_of_a_month(self):
        """D-195."""
        response = self.post_entry(
            frequency="yearly", repeat_month="5", repeat_on="business_day", repeat_business_day="1")

        self.assertEqual(response.status_code, 302)
        series = RecurringSeries.objects.get()
        self.assertEqual((series.month, series.business_day, series.day_of_month), (5, 1, None))
        self.assertEqual(
            list(series.entries.values_list("due_date", flat=True)), [date(2027, 5, 3), date(2028, 5, 1)])

    def test_a_yearly_repeat_without_a_month_uses_the_due_dates(self):
        self.post_entry(frequency="yearly")

        series = RecurringSeries.objects.get()
        self.assertEqual((series.month, series.day_of_month), (1, 8))
        self.assertEqual(
            list(series.entries.values_list("due_date", flat=True)), [date(2027, 1, 8), date(2028, 1, 8)])

    def test_the_month_counts_only_on_a_yearly_repeat(self):
        self.post_entry(frequency="four_monthly", repeat_month="5", repeat_day="8")

        self.assertIsNone(RecurringSeries.objects.get().month)
        self.assertEqual(RecurringSeries.objects.get().entries.count(), 6)

    def test_only_the_day_field_of_the_chosen_rule_counts(self):
        # D-166: both day fields sent, one used.
        self.post_entry(frequency="monthly", repeat_on="business_day", repeat_business_day="5", repeat_day="20")

        series = RecurringSeries.objects.get()
        self.assertEqual((series.business_day, series.day_of_month, series.weekday), (5, None, None))

    def test_the_page_shows_one_day_field_per_rule(self):
        # D-166: each day field carries the answer it belongs to; the script hides and disables the others.
        self.client.force_login(self.owner.user)
        response = self.client.get(reverse("finance_entry_create"))

        self.assertContains(response, 'yearly; repeat_on=business_day"')
        self.assertContains(response, 'data-show-when="repeats=on; frequency=yearly"')
        self.assertContains(response, 'data-show-when="repeats=on; frequency=weekly"')
        self.assertContains(response, "js/form-conditions.js")

    def test_a_day_of_the_month_repeat_still_keeps_its_day(self):
        response = self.post_entry(frequency="monthly", repeat_day="31", due_date="2027-01-31")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(RecurringSeries.objects.get().day_of_month, 31)


class FinanceSettingsTests(HolidayBase):
    """The finance settings are the company settings now (Igor, 2026-12-28): currencies and business-day countries."""

    def settings_post(self, **data):
        payload = {
            "name": "Agência Sol", "timezone": "America/Sao_Paulo", "task_reminder_days": "3",
            "currencies": ["BRL"], "business_day_countries": [],
        }
        payload.update(data)
        return self.client.post(reverse("organization_settings"), payload)

    def test_the_old_finance_settings_address_leads_to_the_company_settings(self):
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("finance_settings"))

        target = reverse("organization_settings") + "#finance-settings"
        self.assertRedirects(response, target, fetch_redirect_response=False)

    def test_an_account_manager_is_forbidden_the_old_settings_address(self):
        self.client.force_login(self.manager.user)

        self.assertEqual(self.client.get(reverse("finance_settings")).status_code, 403)

    def test_the_owner_saves_currencies_and_countries_and_it_is_audited(self):
        self.client.force_login(self.owner.user)

        response = self.settings_post(currencies=["BRL", "USD"], business_day_countries=["BR", "US"])

        self.assertRedirects(response, reverse("organization_settings"), fetch_redirect_response=False)
        self.agency.refresh_from_db()
        self.assertEqual(self.agency.currencies, ["BRL", "USD"])
        self.assertEqual(self.agency.business_day_countries, ["BR", "US"])
        event = AuditEvent.objects.get(action="organization.finance_settings_changed")
        self.assertEqual(event.metadata["changes"]["currencies"], {"from": ["BRL"], "to": ["BRL", "USD"]})

    def test_at_least_one_currency_is_required(self):
        self.client.force_login(self.owner.user)

        response = self.settings_post(currencies=[])

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Choose at least one currency.")
        self.agency.refresh_from_db()
        self.assertEqual(self.agency.currencies, ["BRL"])

    def test_no_country_is_allowed_and_an_unknown_one_is_not(self):
        from apps.accounts.company_settings import save_finance_settings

        save_finance_settings(self.owner, ["BRL"], ["BR"])
        save_finance_settings(self.owner, ["BRL"], [])
        self.agency.refresh_from_db()
        self.assertEqual(self.agency.business_day_countries, [])
        with self.assertRaisesMessage(DomainError, "Unknown country code."):
            save_finance_settings(self.owner, ["BRL"], ["ZZ"])

    def test_the_finance_pages_take_their_currencies_from_the_company(self):
        self.agency.currencies = ["BRL", "EUR"]
        self.agency.save(update_fields=["currencies"])
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("finance_entry_create"))

        self.assertContains(response, 'value="EUR"')
        self.assertNotContains(response, 'value="MXN"')
