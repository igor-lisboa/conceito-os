"""Repeat days (D-156 answers A, B and C; FIN-014) and the finance business-day country (CAL-043, CAL-044)."""

from datetime import date
from decimal import Decimal

from django.urls import reverse

from apps.core.exceptions import DomainError
from apps.core.models import AuditEvent
from apps.finance import preferences, recurring
from apps.finance.models import FinanceSettings, RecurringSeries
from apps.holidays.models import Holiday

from .test_entries import EntryBase


class HolidayBase(EntryBase):
    def setUp(self):
        super().setUp()
        for day in (date(2027, 1, 1), date(2028, 1, 1)):
            Holiday.objects.create(country="BR", date=day, name="New Year's Day", source="test")
        Holiday.objects.create(country="BR", date=date(2027, 12, 25), name="Christmas", source="test")


class WeeklyRepeatTests(HolidayBase):
    def test_weekly_repeats_on_the_chosen_weekday_for_12_months(self):
        # 2027-01-04 is a Monday; the chosen day is Wednesday (2). The first Wednesday on or after the due date.
        dates = recurring.occurrence_dates(date(2027, 1, 4), None, "weekly", weekday=2)

        self.assertEqual(dates[0], date(2027, 1, 6))
        self.assertTrue(all(day.weekday() == 2 for day in dates))
        self.assertTrue(all((later - earlier).days == 7 for earlier, later in zip(dates, dates[1:], strict=False)))
        self.assertEqual(len(dates), 52)
        self.assertLess(dates[-1], date(2028, 1, 4))

    def test_weekly_needs_a_weekday(self):
        with self.assertRaisesMessage(DomainError, "Choose a day of the week."):
            recurring.occurrence_dates(date(2027, 1, 4), None, "weekly")


class BusinessDayRepeatTests(HolidayBase):
    def test_monthly_repeats_on_the_nth_business_day_of_the_country(self):
        # 2027-01-01 is a holiday (Friday). January's 5th business day is Jan 8; February's is Feb 5.
        dates = recurring.occurrence_dates(date(2027, 1, 8), None, "monthly", business_day=5, country="BR")

        self.assertEqual(dates[0], date(2027, 1, 8))
        self.assertEqual(dates[1], date(2027, 2, 5))
        # The window is 12 months from the first due date (FIN-014): January 2028's fifth business day (Jan 7) falls
        # before Jan 8, so this series has 13 entries. Recorded as a Claude's call in calendar-seasonal CAL-044.
        self.assertEqual(dates[-1], date(2028, 1, 7))
        self.assertEqual(len(dates), 13)

    def test_a_business_day_needs_a_country(self):
        with self.assertRaisesMessage(DomainError, "Choose the country for business days in the finance settings."):
            recurring.occurrence_dates(date(2027, 1, 8), None, "monthly", business_day=5, country="")

    def test_a_business_day_can_only_repeat_monthly(self):
        with self.assertRaisesMessage(DomainError, "A business day can only repeat monthly."):
            recurring.occurrence_dates(date(2027, 1, 8), None, "quarterly", business_day=5, country="BR")

    def test_creating_a_business_day_series_stores_the_rule_and_its_entries(self):
        preferences.save_business_day_country(self.owner, "BR")
        created = recurring.create_recurring(
            self.owner, due_date=date(2027, 1, 8), frequency="monthly", business_day=5,
            description="Aluguel", entry_type="expense", category_pk=self.expense.pk, amount=Decimal("900"),
        )

        series = RecurringSeries.objects.get()
        self.assertEqual(series.business_day, 5)
        self.assertIsNone(series.day_of_month)
        self.assertEqual(len(created), 13)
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

    def test_a_business_day_repeat_without_a_country_says_so(self):
        response = self.post_entry(frequency="monthly", repeat_on="business_day", repeat_business_day="5")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Choose the country for business days in the finance settings.")
        self.assertFalse(RecurringSeries.objects.exists())

    def test_a_business_day_repeat_creates_the_series_once_a_country_is_set(self):
        preferences.save_business_day_country(self.owner, "BR")

        response = self.post_entry(frequency="monthly", repeat_on="business_day", repeat_business_day="5")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(RecurringSeries.objects.get().business_day, 5)

    def test_a_day_of_the_month_repeat_still_keeps_its_day(self):
        response = self.post_entry(frequency="monthly", repeat_day="31", due_date="2027-01-31")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(RecurringSeries.objects.get().day_of_month, 31)


class FinanceSettingsTests(HolidayBase):
    def test_the_owner_saves_the_business_day_country_and_it_is_audited(self):
        """FIN-030: the owner saves the business-day country and the change is audited."""
        self.client.force_login(self.owner.user)

        response = self.client.post(reverse("finance_settings"), {"business_day_country": "BR"})

        self.assertRedirects(response, reverse("finance_settings"))
        self.assertEqual(preferences.business_day_country(self.agency), "BR")
        self.assertTrue(AuditEvent.objects.filter(action="finance.settings_changed").exists())

    def test_a_blank_country_is_allowed_and_an_unknown_one_is_not(self):
        preferences.save_business_day_country(self.owner, "BR")
        preferences.save_business_day_country(self.owner, "")
        self.assertEqual(preferences.business_day_country(self.agency), "")
        with self.assertRaisesMessage(DomainError, "Unknown country code."):
            preferences.save_business_day_country(self.owner, "ZZ")
        self.assertEqual(FinanceSettings.objects.get().business_day_country, "")

    def test_an_account_manager_is_forbidden_the_settings(self):
        self.client.force_login(self.manager.user)

        self.assertEqual(self.client.get(reverse("finance_settings")).status_code, 403)
        self.assertEqual(self.client.post(reverse("finance_settings"), {"business_day_country": "BR"}).status_code, 403)
