"""Recurring entries (DLV-072; FIN-014, FIN-015, FIN-017; D-68)."""

from datetime import date
from decimal import Decimal

from django.urls import reverse

from apps.core.exceptions import DomainError
from apps.core.models import AuditEvent
from apps.finance import entries, recurring
from apps.finance.models import EntryStatus, FinanceEntry, RecurringSeries

from .test_entries import EntryBase


class OccurrenceDateTests(EntryBase):
    def test_monthly_from_the_31st_falls_on_the_last_day_of_short_months(self):
        dates = recurring.occurrence_dates(date(2026, 1, 31), 31, "monthly")

        self.assertEqual(len(dates), 12)
        self.assertEqual(dates[0], date(2026, 1, 31))
        self.assertEqual(dates[1], date(2026, 2, 28))
        self.assertEqual(dates[2], date(2026, 3, 31))
        self.assertEqual(dates[-1], date(2026, 12, 31))

    def test_leap_february_takes_the_29th(self):
        dates = recurring.occurrence_dates(date(2028, 1, 29), 29, "monthly")

        self.assertIn(date(2028, 2, 29), dates)
        self.assertEqual(len(dates), 12)

    def test_the_window_is_twelve_months_from_the_first_due_date(self):
        # 2027-02-10 is the 13th month after 2026-02-10, so it is outside the window
        dates = recurring.occurrence_dates(date(2026, 2, 10), 10, "monthly")

        self.assertEqual(len(dates), 12)
        self.assertNotIn(date(2027, 2, 10), dates)
        self.assertEqual(dates[-1], date(2027, 1, 10))

    def test_quarterly_gives_four_entries_in_the_window(self):
        dates = recurring.occurrence_dates(date(2026, 2, 10), 10, "quarterly")

        self.assertEqual(dates, [date(2026, 2, 10), date(2026, 5, 10), date(2026, 8, 10), date(2026, 11, 10)])

    def test_quarterly_from_the_31st_clamps_each_quarter(self):
        dates = recurring.occurrence_dates(date(2026, 1, 31), 31, "quarterly")

        self.assertEqual(dates, [date(2026, 1, 31), date(2026, 4, 30), date(2026, 7, 31), date(2026, 10, 31)])

    def test_yearly_gives_one_entry_in_the_window(self):
        self.assertEqual(recurring.occurrence_dates(date(2026, 3, 5), 5, "yearly"), [date(2026, 3, 5)])

    def test_an_unknown_frequency_or_day_is_refused(self):
        with self.assertRaisesMessage(DomainError, "Unknown frequency."):
            recurring.occurrence_dates(date(2026, 1, 1), 1, "weekly")
        with self.assertRaisesMessage(DomainError, "Enter a day between 1 and 31."):
            recurring.occurrence_dates(date(2026, 1, 1), 32, "monthly")


class CreateSeriesTests(EntryBase):
    def test_creating_a_repeating_entry_makes_one_series_with_its_entries_pending(self):
        created = recurring.create_recurring(
            self.owner, due_date=date(2026, 1, 31), day_of_month=31, frequency="monthly",
            description="Assinatura", entry_type="expense", category_pk=self.expense.pk,
            amount=Decimal("99.90"), client_pk=None, notes="", status=EntryStatus.PENDING.value, paid_on=None,
        )

        self.assertEqual(len(created), 12)
        series = RecurringSeries.objects.get()
        self.assertEqual(FinanceEntry.objects.filter(series=series).count(), 12)
        self.assertTrue(all(e.status == EntryStatus.PENDING.value for e in created))
        self.assertTrue(AuditEvent.objects.filter(action="finance.series_created").exists())


class EditScopeTests(EntryBase):
    def setUp(self):
        super().setUp()
        self.created = recurring.create_recurring(
            self.owner, due_date=date(2026, 1, 15), day_of_month=15, frequency="monthly",
            description="Hospedagem", entry_type="expense", category_pk=self.expense.pk,
            amount=Decimal("50"), client_pk=None, notes="", status=EntryStatus.PENDING.value, paid_on=None,
        )
        self.by_month = {e.due_date.month: e for e in self.created}

    def test_editing_one_entry_leaves_the_others_of_the_series_unchanged(self):
        entry = self.by_month[6]

        entries.update_entry(
            self.owner, entry, description="Hospedagem nova", entry_type="expense",
            category_pk=self.expense.pk, amount=Decimal("80"), due_date=entry.due_date,
        )

        self.assertEqual(FinanceEntry.objects.get(pk=entry.pk).amount, Decimal("80"))
        self.assertEqual(FinanceEntry.objects.filter(amount=Decimal("50")).count(), 11)

    def test_the_future_scope_changes_this_entry_and_the_future_pending_ones(self):
        entry = self.by_month[6]
        entry = entries.update_entry(
            self.owner, entry, description="Hospedagem nova", entry_type="expense",
            category_pk=self.expense.pk, amount=Decimal("80"), due_date=entry.due_date,
        )

        count = recurring.update_future(self.owner, entry.pk, {
            "description": entry.description, "type": entry.type, "category": entry.category,
            "amount": entry.amount, "client": None, "notes": "",
        })

        self.assertEqual(count, 6)  # July to December; this entry is changed too, and the five before it are not
        self.assertEqual(FinanceEntry.objects.filter(amount=Decimal("80")).count(), 7)
        self.assertEqual(FinanceEntry.objects.filter(amount=Decimal("50")).count(), 5)
        self.assertTrue(AuditEvent.objects.filter(action="finance.entries_updated_from").exists())

    def test_paid_entries_never_change_with_the_future_scope(self):
        paid = self.by_month[9]
        entries.set_status(self.owner, paid.pk, EntryStatus.PAID.value)

        recurring.update_future(self.owner, self.by_month[6].pk, {
            "description": "X", "type": "expense", "category": self.expense, "amount": Decimal("80"),
            "client": None, "notes": "",
        })

        paid.refresh_from_db()
        self.assertEqual(paid.amount, Decimal("50"))
        self.assertEqual(paid.description, "Hospedagem")

    def test_a_single_entry_outside_a_series_has_no_future_scope(self):
        plain = self.new()

        with self.assertRaisesMessage(DomainError, "This entry does not repeat."):
            recurring.update_future(self.owner, plain.pk, {})


class StopRepeatingTests(EntryBase):
    def setUp(self):
        super().setUp()
        self.created = recurring.create_recurring(
            self.owner, due_date=date(2026, 1, 15), day_of_month=15, frequency="monthly",
            description="Hospedagem", entry_type="expense", category_pk=self.expense.pk,
            amount=Decimal("50"), client_pk=None, notes="", status=EntryStatus.PENDING.value, paid_on=None,
        )
        self.by_month = {e.due_date.month: e for e in self.created}

    def test_stop_removes_only_the_future_pending_entries(self):
        entries.set_status(self.owner, self.by_month[8].pk, EntryStatus.PAID.value)

        removed = recurring.stop_repeating(self.owner, self.by_month[6].pk)

        # July, September, October, November, December are removed; August is paid and stays
        self.assertEqual(removed, 5)
        series = self.by_month[6].series
        remaining = set(FinanceEntry.objects.filter(series=series).values_list("due_date__month", flat=True))
        self.assertEqual(remaining, {1, 2, 3, 4, 5, 6, 8})
        self.assertTrue(AuditEvent.objects.filter(action="finance.series_stopped").exists())

    def test_stop_on_an_entry_that_does_not_repeat_is_refused(self):
        with self.assertRaisesMessage(DomainError, "This entry does not repeat."):
            recurring.stop_repeating(self.owner, self.new().pk)


class RecurringPageTests(EntryBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.owner.user)

    def post_repeating(self, **overrides):
        data = {
            "description": "Software", "entry_type": "expense", "category": self.expense.pk,
            "amount": "99,90", "due_date": "2026-01-31", "client": "", "status": "pending", "paid_on": "",
            "notes": "", "repeats": "on", "repeat_day": "", "frequency": "monthly",
        }
        data.update(overrides)
        return self.client.post(reverse("finance_entry_create"), data)

    def test_the_form_creates_the_twelve_entries(self):
        self.post_repeating()

        self.assertEqual(FinanceEntry.objects.count(), 12)
        self.assertEqual(FinanceEntry.objects.filter(due_date=date(2026, 2, 28)).count(), 1)

    def test_a_repeating_entry_must_choose_a_frequency_and_start_pending(self):
        response = self.post_repeating(frequency="", status="paid", paid_on="2026-01-31")

        self.assertContains(response, "Choose how often it repeats.")
        self.assertContains(response, "A repeating entry starts pending.")
        self.assertFalse(FinanceEntry.objects.exists())

    def test_the_stop_button_shows_on_a_repeating_entry_and_works(self):
        self.post_repeating()
        first = FinanceEntry.objects.get(due_date=date(2026, 1, 31))

        page = self.client.get(reverse("finance_entries"), {"month": "2026-01"})
        self.assertContains(page, reverse("finance_entry_stop", args=[first.pk]))
        self.client.post(reverse("finance_entry_stop", args=[first.pk]))

        self.assertEqual(FinanceEntry.objects.count(), 1)

    def test_the_edit_page_of_a_repeating_entry_offers_the_scope(self):
        self.post_repeating()
        second = FinanceEntry.objects.get(due_date=date(2026, 2, 28))

        response = self.client.get(reverse("finance_entry_edit", args=[second.pk]))

        self.assertContains(response, "This entry and the future pending ones")
        self.assertNotContains(response, "Repeats?")

    def test_a_manager_gets_403_on_stop(self):
        self.post_repeating()
        first = FinanceEntry.objects.get(due_date=date(2026, 1, 31))
        self.client.force_login(self.manager.user)

        self.assertEqual(self.client.post(reverse("finance_entry_stop", args=[first.pk])).status_code, 403)
        self.assertEqual(FinanceEntry.objects.count(), 12)
