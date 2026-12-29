"""Recurring entries (DLV-072; FIN-014, FIN-015, FIN-017; D-68)."""

from datetime import date
from decimal import Decimal
from unittest import mock

from django.urls import reverse
from django.utils import timezone

from apps.clients.services import create_client
from apps.core.exceptions import DomainError
from apps.core.models import AuditEvent
from apps.core.testing import make_organization, make_owner
from apps.finance import entries, recurring
from apps.finance.models import EntryStatus, FinanceEntry, RecurringSeries
from apps.holidays.models import Holiday

from .test_entries import EntryBase


class Year2026Base(EntryBase):
    """The company's today is in 2026, so a series is filled up to 2027-12-31 (D-196)."""

    def setUp(self):
        super().setUp()
        self.go_to(date(2026, 6, 1))

    def go_to(self, today):
        patcher = mock.patch("apps.finance.recurring.company_today", return_value=today)
        patcher.start()
        self.addCleanup(patcher.stop)


class OccurrenceDateTests(EntryBase):
    def test_monthly_from_the_31st_falls_on_the_last_day_of_short_months(self):
        dates = recurring.occurrence_dates(date(2026, 1, 31), 31, "monthly", until=date(2026, 12, 31))

        self.assertEqual(len(dates), 12)
        self.assertEqual(dates[0], date(2026, 1, 31))
        self.assertEqual(dates[1], date(2026, 2, 28))
        self.assertEqual(dates[2], date(2026, 3, 31))
        self.assertEqual(dates[-1], date(2026, 12, 31))

    def test_leap_february_takes_the_29th(self):
        dates = recurring.occurrence_dates(date(2028, 1, 29), 29, "monthly", until=date(2028, 12, 31))

        self.assertIn(date(2028, 2, 29), dates)
        self.assertEqual(len(dates), 12)

    def test_the_last_day_asked_for_is_included(self):
        dates = recurring.occurrence_dates(date(2026, 2, 10), 10, "monthly", until=date(2027, 1, 10))

        self.assertEqual(len(dates), 12)
        self.assertEqual(dates[-1], date(2027, 1, 10))

    def test_quarterly_gives_four_entries_a_year(self):
        dates = recurring.occurrence_dates(date(2026, 2, 10), 10, "quarterly", until=date(2026, 12, 31))

        self.assertEqual(dates, [date(2026, 2, 10), date(2026, 5, 10), date(2026, 8, 10), date(2026, 11, 10)])

    def test_quarterly_from_the_31st_clamps_each_quarter(self):
        dates = recurring.occurrence_dates(date(2026, 1, 31), 31, "quarterly", until=date(2026, 12, 31))

        self.assertEqual(dates, [date(2026, 1, 31), date(2026, 4, 30), date(2026, 7, 31), date(2026, 10, 31)])

    def test_yearly_gives_one_entry_a_year(self):
        dates = recurring.occurrence_dates(date(2026, 3, 5), 5, "yearly", until=date(2027, 12, 31))

        self.assertEqual(dates, [date(2026, 3, 5), date(2027, 3, 5)])

    def test_an_unknown_frequency_or_day_is_refused(self):
        with self.assertRaisesMessage(DomainError, "Unknown frequency."):
            recurring.occurrence_dates(date(2026, 1, 1), 1, "daily", until=date(2026, 12, 31))
        with self.assertRaisesMessage(DomainError, "Enter a day between 1 and 31."):
            recurring.occurrence_dates(date(2026, 1, 1), 32, "monthly", until=date(2026, 12, 31))


class CreateSeriesTests(Year2026Base):
    def test_creating_a_repeating_entry_makes_one_series_with_its_entries_pending(self):
        created = recurring.create_recurring(
            self.owner, due_date=date(2026, 1, 31), day_of_month=31, frequency="monthly",
            description="Assinatura", entry_type="expense", category_pk=self.expense.pk,
            amount=Decimal("99.90"), client_pk=None, notes="", status=EntryStatus.PENDING.value, paid_on=None,
        )

        self.assertEqual(len(created), 24)  # this year and the next one, in full (D-196)
        self.assertEqual(created[-1].due_date, date(2027, 12, 31))
        series = RecurringSeries.objects.get()
        self.assertEqual(series.filled_until, date(2027, 12, 31))
        self.assertEqual(FinanceEntry.objects.filter(series=series).count(), 24)
        self.assertTrue(all(e.status == EntryStatus.PENDING.value for e in created))
        self.assertTrue(AuditEvent.objects.filter(action="finance.series_created").exists())


class EditScopeTests(Year2026Base):
    def setUp(self):
        super().setUp()
        self.created = recurring.create_recurring(
            self.owner, due_date=date(2026, 1, 15), day_of_month=15, frequency="monthly",
            description="Hospedagem", entry_type="expense", category_pk=self.expense.pk,
            amount=Decimal("50"), client_pk=None, notes="", status=EntryStatus.PENDING.value, paid_on=None,
        )
        self.by_month = {e.due_date.month: e for e in self.created if e.due_date.year == 2026}

    def test_editing_one_entry_leaves_the_others_of_the_series_unchanged(self):
        entry = self.by_month[6]

        entries.update_entry(
            self.owner, entry, description="Hospedagem nova", entry_type="expense",
            category_pk=self.expense.pk, amount=Decimal("80"), due_date=entry.due_date,
        )

        self.assertEqual(FinanceEntry.objects.get(pk=entry.pk).amount, Decimal("80"))
        self.assertEqual(FinanceEntry.objects.filter(amount=Decimal("50")).count(), 23)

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

        self.assertEqual(count, 18)  # July 2026 to December 2027, without this entry itself
        self.assertEqual(FinanceEntry.objects.filter(amount=Decimal("80")).count(), 19)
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


class StopRepeatingTests(Year2026Base):
    def setUp(self):
        super().setUp()
        self.created = recurring.create_recurring(
            self.owner, due_date=date(2026, 1, 15), day_of_month=15, frequency="monthly",
            description="Hospedagem", entry_type="expense", category_pk=self.expense.pk,
            amount=Decimal("50"), client_pk=None, notes="", status=EntryStatus.PENDING.value, paid_on=None,
        )
        self.by_month = {e.due_date.month: e for e in self.created if e.due_date.year == 2026}

    def test_stop_removes_only_the_future_pending_entries(self):
        entries.set_status(self.owner, self.by_month[8].pk, EntryStatus.PAID.value)

        removed = recurring.stop_repeating(self.owner, self.by_month[6].pk)

        # July, September to December and all of 2027 are removed; August is paid and stays
        self.assertEqual(removed, 17)
        series = self.by_month[6].series
        remaining = set(FinanceEntry.objects.filter(series=series).values_list("due_date__month", flat=True))
        self.assertEqual(remaining, {1, 2, 3, 4, 5, 6, 8})
        self.assertTrue(AuditEvent.objects.filter(action="finance.series_stopped").exists())

    def test_stop_on_an_entry_that_does_not_repeat_is_refused(self):
        with self.assertRaisesMessage(DomainError, "This entry does not repeat."):
            recurring.stop_repeating(self.owner, self.new().pk)


class RecurringPageTests(Year2026Base):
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

    def test_the_form_creates_the_entries_of_this_year_and_the_next(self):
        self.post_repeating()

        self.assertEqual(FinanceEntry.objects.count(), 24)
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
        self.assertEqual(FinanceEntry.objects.count(), 24)


class NewYearTests(Year2026Base):
    """FIN-014, D-196: always this year and the next one, filled again when a year starts."""

    def repeat(self, **overrides):
        values = {
            "due_date": date(2026, 3, 10), "day_of_month": 10, "frequency": "monthly", "description": "Hospedagem",
            "entry_type": "expense", "category_pk": self.expense.pk, "amount": Decimal("50"), **overrides,
        }
        return recurring.create_recurring(self.owner, **values)

    def due_dates(self, year):
        return [entry.due_date for entry in FinanceEntry.objects.filter(due_date__year=year).order_by("due_date")]

    def test_a_new_year_adds_the_year_after_it_once(self):
        self.repeat()
        recurring.extend_repeats(self.owner)
        self.assertEqual((len(self.due_dates(2026)), len(self.due_dates(2027)), len(self.due_dates(2028))), (10, 12, 0))

        self.go_to(date(2027, 1, 1))
        recurring.extend_repeats(self.owner)
        recurring.extend_repeats(self.owner)

        self.assertEqual((len(self.due_dates(2027)), len(self.due_dates(2028)), len(self.due_dates(2029))), (12, 12, 0))
        event = AuditEvent.objects.get(action="finance.series_extended")
        self.assertIsNone(event.actor)
        self.assertEqual(event.metadata, {"entries": 12, "until": "2028-12-31"})

    def test_a_yearly_repeat_gets_its_entry_of_each_year(self):
        self.repeat(frequency="yearly", day_of_month=None, business_day=1, month=5, due_date=date(2026, 5, 1))
        self.go_to(date(2028, 2, 1))  # nobody opened Finance in 2027: nothing is lost
        recurring.extend_repeats(self.owner)

        self.assertEqual(
            [entry.due_date for entry in FinanceEntry.objects.order_by("due_date")],
            [date(2026, 5, 1), date(2027, 5, 3), date(2028, 5, 1), date(2029, 5, 1)],
        )

    def test_the_new_entries_copy_the_latest_one_and_start_pending(self):
        created = self.repeat()
        FinanceEntry.objects.filter(due_date=date(2027, 12, 10)).update(
            amount=Decimal("80"), currency="USD", status=EntryStatus.PAID.value)
        self.go_to(date(2027, 1, 1))
        recurring.extend_repeats(self.owner)

        new = FinanceEntry.objects.get(due_date=date(2028, 1, 10))
        self.assertEqual((new.amount, new.currency, new.status), (Decimal("80"), "USD", EntryStatus.PENDING.value))
        self.assertEqual(new.series_id, created[0].series_id)

    def test_a_stopped_series_and_a_deleted_entry_do_not_come_back(self):
        stopped = self.repeat(description="Parada")
        recurring.stop_repeating(self.owner, stopped[3].pk)
        kept = self.repeat(description="Segue")
        entries.delete_entry(self.owner, kept[5].pk)
        self.go_to(date(2027, 1, 1))
        recurring.extend_repeats(self.owner)

        self.assertEqual(FinanceEntry.objects.filter(description="Parada").count(), 4)
        self.assertEqual(FinanceEntry.objects.filter(description="Segue").count(), 22 - 1 + 12)

    def test_a_series_with_no_entry_left_ends(self):
        for entry in self.repeat(frequency="yearly"):
            entries.delete_entry(self.owner, entry.pk)
        self.go_to(date(2027, 1, 1))
        recurring.extend_repeats(self.owner)

        self.assertFalse(FinanceEntry.objects.exists())
        self.assertTrue(RecurringSeries.objects.get().stopped)

    def test_an_archived_client_gets_no_new_entries_until_it_is_back(self):
        client = create_client(self.owner, name="Clínica")
        self.repeat(client_pk=client.pk)
        client.archived_at = timezone.now()
        client.save(update_fields=["archived_at"])
        self.go_to(date(2027, 1, 1))
        recurring.extend_repeats(self.owner)
        self.assertEqual(self.due_dates(2028), [])

        client.archived_at = None
        client.save(update_fields=["archived_at"])
        recurring.extend_repeats(self.owner)
        self.assertEqual(len(self.due_dates(2028)), 12)

    def test_another_company_is_left_alone(self):
        self.repeat()
        other = make_owner(make_organization("Outra"))
        self.go_to(date(2027, 1, 1))
        recurring.extend_repeats(other)

        self.assertEqual(self.due_dates(2028), [])

    def test_a_business_day_waits_for_the_holidays_and_the_page_says_so(self):
        self.agency.business_day_countries = ["BR"]
        self.agency.save(update_fields=["business_day_countries"])
        Holiday.objects.create(country="BR", date=date(2026, 1, 1), name="New Year's Day", source="test")
        self.repeat(day_of_month=None, business_day=5)
        self.assertEqual(self.due_dates(2027), [])
        self.client.force_login(self.owner.user)
        self.assertContains(self.client.get(reverse("finance_entries")), "holidays of next year are not imported yet")

        Holiday.objects.create(country="BR", date=date(2027, 1, 1), name="New Year's Day", source="test")
        page = self.client.get(reverse("finance_annual"))

        self.assertNotContains(page, "holidays of next year are not imported yet")
        self.assertEqual(len(self.due_dates(2027)), 12)

    def test_every_finance_tab_fills_the_new_year(self):
        self.client.force_login(self.owner.user)
        for name in ("finance_entries", "finance_cash_flow", "finance_annual"):
            with self.subTest(name):
                FinanceEntry.objects.all().delete()
                RecurringSeries.objects.all().delete()
                self.go_to(date(2026, 6, 1))
                self.repeat()
                self.go_to(date(2027, 1, 1))
                self.client.get(reverse(name))
                self.assertEqual(len(self.due_dates(2028)), 12)

    def test_a_first_date_too_far_back_is_refused(self):
        with self.assertRaisesMessage(DomainError, "A repeating entry cannot start more than 5 years ago."):
            self.repeat(due_date=date(2016, 3, 10))
