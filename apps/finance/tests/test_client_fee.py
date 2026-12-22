"""Client fee becomes recurring income (DLV-073; FIN-016 to FIN-018, CLI-019, G-16).

Tests cite the rules they check. Dates come from the company's today so they hold on any day.
"""

from datetime import date
from decimal import Decimal

from django.utils import timezone

from apps.clients import services as client_services
from apps.clients.models import Client
from apps.core.exceptions import DomainError, Forbidden
from apps.core.models import AuditEvent
from apps.core.timezones import company_today
from apps.finance import client_fee, entries, recurring
from apps.finance.models import EntryStatus, FinanceCategory, FinanceEntry, SeriesKind

from .test_categories import CategoryBase


class ClientFeeBase(CategoryBase):
    def setUp(self):
        super().setUp()
        self.today = company_today(self.agency)
        self.customer = Client.objects.create(organization=self.agency, name="Padaria")

    def set_fee(self, membership=None, fee="1500.00", due_day=10, starts_on=None, effective=None, **extra):
        return client_services.update_client_admin(
            membership or self.owner,
            self.customer,
            active=True,
            fee_effective_month=effective,
            monthly_fee=None if fee is None else Decimal(fee),
            starts_on=starts_on if starts_on is not None else self.today,
            due_day=due_day,
            **extra,
        )

    def fee_entries(self):
        return FinanceEntry.objects.filter(client=self.customer, series__kind=SeriesKind.CLIENT_FEE.value).order_by(
            "due_date"
        )


class CreateFeeEntriesTests(ClientFeeBase):
    def test_a_fee_creates_one_recurring_income_per_month_twelve_months_ahead(self):
        self.set_fee()

        entries_ = list(self.fee_entries())
        self.assertGreaterEqual(len(entries_), 12)
        horizon = recurring.add_months(self.today, 12)
        for entry in entries_:
            self.assertEqual(entry.type, "income")
            self.assertEqual(entry.category.name, "Receita recorrente")
            self.assertEqual(entry.client, self.customer)
            self.assertEqual(entry.status, EntryStatus.PENDING.value)
            self.assertEqual(entry.due_date.day, 10)
            self.assertLessEqual(entry.due_date, horizon)
        months = [(e.due_date.year, e.due_date.month) for e in entries_]
        self.assertEqual(len(months), len(set(months)), "one entry per month")

    def test_the_series_is_a_client_fee_series_linked_to_the_client(self):
        self.set_fee()

        series = FinanceEntry.objects.filter(client=self.customer).first().series
        self.assertEqual(series.kind, SeriesKind.CLIENT_FEE.value)
        self.assertEqual(series.client, self.customer)

    def test_no_fee_or_no_due_day_creates_nothing(self):
        self.set_fee(fee=None)
        self.assertFalse(self.fee_entries().exists())

        self.set_fee(fee="900.00", due_day=None)
        self.assertFalse(self.fee_entries().exists())

    def test_creating_entries_is_audited_with_ids_only(self):
        self.set_fee()

        event = AuditEvent.objects.get(action=client_fee.FEE_SERIES_CREATED)
        self.assertNotIn("Padaria", str(event.metadata))

    def test_saving_again_does_not_duplicate_entries(self):
        self.set_fee()
        count = self.fee_entries().count()

        self.set_fee()

        self.assertEqual(self.fee_entries().count(), count)


class FeeChangeTests(ClientFeeBase):
    def setUp(self):
        super().setUp()
        self.set_fee()
        self.effective = recurring.add_months(self.today, 2).replace(day=1)  # the month after next

    def test_a_change_takes_the_new_fee_from_the_chosen_month_only(self):
        before = self.fee_entries().filter(due_date__lt=self.effective).first()

        self.set_fee(fee="2000.00", effective=self.effective)

        self.assertEqual(self.fee_entries().get(pk=before.pk).amount, before.amount)
        later = self.fee_entries().filter(due_date__gte=self.effective)
        self.assertTrue(later.exists())
        for entry in later:
            self.assertEqual(entry.amount, 2000)

    def test_paid_entries_never_change(self):
        paid = self.fee_entries().filter(due_date__gte=self.effective).first()
        entries.set_status(self.owner, paid.pk, EntryStatus.PAID.value, paid_on=self.today)

        self.set_fee(fee="2000.00", effective=self.effective)

        paid.refresh_from_db()
        self.assertEqual(paid.amount, 1500)
        self.assertEqual(paid.status, EntryStatus.PAID.value)

    def test_a_change_needs_the_month_it_applies_from(self):
        with self.assertRaisesMessage(DomainError, "Choose the month from which the new fee applies."):
            self.set_fee(fee="2000.00")

        self.customer.refresh_from_db()
        self.assertEqual(str(self.customer.monthly_fee), "1500.00")

    def test_a_change_cannot_reach_a_past_month(self):
        past = self.today.replace(day=1)
        past = date(past.year - 1, past.month, 1)

        with self.assertRaisesMessage(DomainError, "The month from which the fee changes cannot be in the past."):
            self.set_fee(fee="2000.00", effective=past)

    def test_a_due_day_change_moves_pending_entries_from_the_month(self):
        self.set_fee(due_day=20, effective=self.effective)

        for entry in self.fee_entries().filter(due_date__gte=self.effective):
            self.assertEqual(entry.due_date.day, 20)
        self.assertNotEqual(self.fee_entries().first().due_date.day, 20)

    def test_a_non_owner_cannot_apply_a_fee(self):
        with self.assertRaises(Forbidden):
            client_fee.apply_client_fee(
                self.manager,
                self.customer,
                old_fee=None,
                old_due_day=None,
                new_fee=10,
                new_starts_on=self.today,
                new_due_day=5,
            )


class CategoryRuleTests(ClientFeeBase):
    def test_an_archived_fee_category_refuses_the_fee(self):
        category = FinanceCategory.objects.get(name="Receita recorrente")
        category.archived_at = timezone.now()
        category.save(update_fields=["archived_at"])

        with self.assertRaisesMessage(DomainError, "Unarchive the category Receita recorrente to receive client fees."):
            self.set_fee()


class InactiveClientTests(ClientFeeBase):
    def setUp(self):
        super().setUp()
        self.set_fee()

    def deactivate(self, decision=None):
        return client_services.update_client_admin(
            self.owner,
            self.customer,
            active=False,
            fee_on_inactive=decision,
            monthly_fee=self.customer.monthly_fee,
            starts_on=self.customer.starts_on,
            due_day=self.customer.due_day,
        )

    def test_setting_inactive_asks_what_to_do_with_future_fee_entries(self):
        with self.assertRaisesMessage(DomainError, "Choose whether to remove the client's future fee entries."):
            self.deactivate()

        self.customer.refresh_from_db()
        self.assertIsNone(self.customer.archived_at)

    def test_remove_deletes_future_pending_entries_and_keeps_paid_ones(self):
        total_before = FinanceEntry.all_objects.filter(client=self.customer).count()
        paid = self.fee_entries().first()
        entries.set_status(self.owner, paid.pk, EntryStatus.PAID.value, paid_on=self.today)
        future_count = self.fee_entries().filter(due_date__gt=self.today).count()
        self.assertGreater(future_count, 0)

        self.deactivate("remove")

        self.customer.refresh_from_db()
        self.assertIsNotNone(self.customer.archived_at)
        self.assertEqual(self.fee_entries().count(), 1)
        self.assertEqual(self.fee_entries().get().pk, paid.pk)
        self.assertEqual(FinanceEntry.all_objects.filter(client=self.customer).count(), total_before)
        deleted = FinanceEntry.all_objects.filter(client=self.customer, deleted_at__isnull=False)
        self.assertEqual(deleted.count(), future_count - 1)
        self.assertTrue(AuditEvent.objects.filter(action=client_fee.FEE_ENTRIES_REMOVED).exists())

    def test_keep_leaves_every_fee_entry_and_archives_the_client(self):
        count = self.fee_entries().count()

        self.deactivate("keep")

        self.customer.refresh_from_db()
        self.assertIsNotNone(self.customer.archived_at)
        self.assertEqual(self.fee_entries().count(), count)

    def test_a_client_without_future_entries_needs_no_answer(self):
        FinanceEntry.objects.filter(client=self.customer).update(status=EntryStatus.PAID.value, paid_at=timezone.now())

        self.deactivate()

        self.customer.refresh_from_db()
        self.assertIsNotNone(self.customer.archived_at)
