"""Client fee becomes recurring income (DLV-073; FIN-016 to FIN-018, CLI-019, G-16).

Tests cite the rules they check. Dates come from the company's today so they hold on any day.
"""

from datetime import date
from decimal import Decimal
from unittest import mock

from django.urls import reverse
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
    def test_a_fee_creates_one_recurring_income_per_month_until_the_end_of_next_year(self):
        self.set_fee()

        entries_ = list(self.fee_entries())
        horizon = date(self.today.year + 1, 12, 31)
        self.assertEqual(entries_[-1].due_date, date(self.today.year + 1, 12, 10))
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


class HandEditedFeeTests(ClientFeeBase):
    """An entry the owner edited by hand is left as it is by a fee change (FIN-017)."""

    def setUp(self):
        super().setUp()
        self.set_fee()
        self.effective = recurring.add_months(self.today, 2).replace(day=1)
        self.edited = self.fee_entries().filter(due_date__gte=self.effective).first()

    def edit(self, **changes):
        entry = self.edited
        values = {
            "description": entry.description, "entry_type": entry.type, "category_pk": entry.category_id,
            "amount": entry.amount, "due_date": entry.due_date, "client_pk": entry.client_id,
        }
        entries.update_entry(self.owner, entry, **{**values, **changes})
        entry.refresh_from_db()

    def test_an_entry_with_an_edited_amount_keeps_it(self):
        self.edit(amount=Decimal("1200.00"))

        self.set_fee(fee="2000.00", effective=self.effective)

        self.edited.refresh_from_db()
        self.assertEqual(self.edited.amount, 1200)
        others = self.fee_entries().filter(due_date__gte=self.effective).exclude(pk=self.edited.pk)
        self.assertEqual({entry.amount for entry in others}, {Decimal("2000.00")})
        self.assertEqual(client_fee.hand_edited_fee_entries(self.owner, self.customer, self.effective).count(), 1)

    def test_a_note_or_description_does_not_count_as_an_edit_of_the_fee(self):
        self.edit(notes="Paid by transfer", description="Mensalidade")

        self.set_fee(fee="2000.00", effective=self.effective)

        self.edited.refresh_from_db()
        self.assertEqual(self.edited.amount, 2000)

    def test_editing_this_and_the_future_entries_marks_them_all(self):
        self.edit(amount=Decimal("1200.00"))
        recurring.update_future(self.owner, self.edited.pk, {"amount": self.edited.amount})

        self.set_fee(fee="2000.00", effective=self.effective)

        kept = self.fee_entries().filter(due_date__gte=self.edited.due_date, edited_by_hand=True)
        self.assertGreater(kept.count(), 1)
        self.assertEqual({entry.amount for entry in kept}, {Decimal("1200.00")})

    def test_an_entry_moved_to_another_month_is_not_created_again(self):
        """FIN-016: one fee per month, also when the owner moved the due date (it used to be charged twice)."""
        count = self.fee_entries().count()
        self.edit(due_date=recurring.add_months(self.edited.due_date, 1).replace(day=2))

        self.set_fee(plan="Gold")

        self.assertEqual(self.fee_entries().count(), count)

    def test_an_entry_the_owner_deleted_is_not_created_again(self):
        """FIN-015: an entry of the series can be deleted on its own, and stays deleted."""
        entries.delete_entry(self.owner, self.edited.pk)
        count = self.fee_entries().count()

        self.set_fee(plan="Gold")

        self.assertEqual(self.fee_entries().count(), count)

    def test_the_entries_come_back_when_a_client_whose_entries_were_removed_is_active_again(self):
        fee = {"monthly_fee": Decimal("1500.00"), "starts_on": self.today, "due_day": 10}
        client_services.update_client_admin(self.owner, self.customer, active=False, fee_on_inactive="remove", **fee)
        self.assertFalse(self.fee_entries().filter(due_date__gt=self.today).exists())

        client_services.update_client_admin(self.owner, self.customer, active=True, **fee)

        self.assertGreaterEqual(self.fee_entries().filter(due_date__gt=self.today).count(), 11)

    def test_the_owner_is_told_how_many_were_left(self):
        self.edit(amount=Decimal("1200.00"))
        self.client.force_login(self.owner.user)

        page = self.client.post(
            reverse("client_edit_admin", args=[self.customer.pk]),
            {"active": "on", "monthly_fee": "2000,00", "starts_on": self.today.isoformat(), "due_day": "10",
             "fee_effective_month": self.effective.isoformat()[:7]},
            follow=True, headers={"accept-language": "en"},
        )

        self.assertContains(page, "Fee entries edited by hand that kept their own values: 1.")


class FeeCurrencyTests(ClientFeeBase):
    """The fee has its own currency (CLI-028, D-197)."""

    def post(self, **data):
        self.agency.currencies = ["USD", "BRL"]
        self.agency.save(update_fields=["currencies"])
        self.client.force_login(self.owner.user)
        payload = {"active": "on", "monthly_fee": "2000,00", "starts_on": self.today.isoformat(), "due_day": "10"}
        return self.client.post(reverse("client_edit_admin", args=[self.customer.pk]), {**payload, **data})

    def test_the_form_saves_the_currency_and_the_entries_take_it(self):
        self.assertRedirects(self.post(fee_currency="USD"), reverse("client_detail", args=[self.customer.pk]))

        self.customer.refresh_from_db()
        self.assertEqual(self.customer.fee_currency, "USD")
        self.assertEqual(set(self.fee_entries().values_list("currency", flat=True)), {"USD"})

    def test_the_form_offers_only_the_currencies_of_the_company(self):
        self.assertEqual(self.post(fee_currency="EUR").status_code, 200)
        self.assertFalse(self.fee_entries().exists())
        page = self.client.get(reverse("client_edit_admin", args=[self.customer.pk]))
        self.assertEqual([code for code, _label in page.context["form"].fields["fee_currency"].choices], ["USD", "BRL"])
        self.assertContains(page, '<option value="USD" selected>')

    def test_a_client_without_a_fee_keeps_its_currency(self):
        self.post(monthly_fee="", fee_currency="USD")

        self.customer.refresh_from_db()
        self.assertEqual(self.customer.fee_currency, "BRL")

    def test_an_unknown_currency_is_refused_by_the_service(self):
        with self.assertRaisesMessage(DomainError, "Unknown currency."):
            self.set_fee(fee_currency="XXX")

    def test_a_currency_change_needs_its_month_and_leaves_the_earlier_entries(self):
        self.set_fee()
        with self.assertRaisesMessage(DomainError, "Choose the month from which the new fee applies."):
            self.set_fee(fee_currency="USD")
        self.customer.refresh_from_db()

        effective = recurring.add_months(self.today, 2).replace(day=1)
        self.set_fee(fee_currency="USD", effective=effective)

        self.assertEqual(
            set(self.fee_entries().filter(due_date__lt=effective).values_list("currency", flat=True)) - {"BRL"}, set())
        self.assertEqual(
            set(self.fee_entries().filter(due_date__gte=effective).values_list("currency", flat=True)), {"USD"})


class NewYearFeeTests(ClientFeeBase):
    """FIN-016, D-197: the fee covers this year and the next, and another year is added when one starts."""

    def setUp(self):
        super().setUp()
        self.go_to(date(2026, 6, 1))
        self.set_fee(starts_on=date(2026, 6, 1), fee_currency="USD")

    def go_to(self, today):
        patcher = mock.patch("apps.finance.client_fee.company_today", return_value=today)
        patcher.start()
        self.addCleanup(patcher.stop)

    def count(self, year):
        return self.fee_entries().filter(due_date__year=year).count()

    def test_a_new_year_adds_the_year_after_it_once_with_the_fee_of_the_client(self):
        self.assertEqual((self.count(2026), self.count(2027), self.count(2028)), (7, 12, 0))
        self.go_to(date(2027, 1, 1))
        client_fee.extend_fees(self.owner)
        client_fee.extend_fees(self.owner)

        self.assertEqual((self.count(2027), self.count(2028), self.count(2029)), (12, 12, 0))
        new = self.fee_entries().get(due_date=date(2028, 1, 10))
        self.assertEqual((new.amount, new.currency, new.status), (1500, "USD", "pending"))
        self.assertEqual(new.fee_month, date(2028, 1, 1))
        self.assertEqual(AuditEvent.objects.filter(action="finance.series_extended").count(), 1)

    def test_no_year_is_lost_when_nobody_opened_finance(self):
        self.go_to(date(2029, 3, 1))
        client_fee.extend_fees(self.owner)

        self.assertEqual([self.count(year) for year in (2028, 2029, 2030)], [12, 12, 12])

    def test_an_archived_client_a_cleared_fee_and_a_stopped_fee_get_nothing(self):
        cases = {
            "archived": lambda: Client.objects.filter(pk=self.customer.pk).update(archived_at=timezone.now()),
            "cleared": lambda: Client.objects.filter(pk=self.customer.pk).update(archived_at=None, monthly_fee=None),
            "stopped": lambda: (
                Client.objects.filter(pk=self.customer.pk).update(monthly_fee=Decimal("1500")),
                recurring.stop_repeating(self.owner, self.fee_entries()[3].pk),
            ),
        }
        self.go_to(date(2027, 1, 1))
        for name, prepare in cases.items():
            with self.subTest(name):
                prepare()
                client_fee.extend_fees(self.owner)
                self.assertEqual(self.count(2028), 0)

    def test_an_archived_category_does_not_break_the_page_or_the_fee(self):
        FinanceCategory.objects.filter(name="Receita recorrente").update(archived_at=timezone.now())
        self.go_to(date(2027, 1, 1))
        self.client.force_login(self.owner.user)

        self.assertEqual(self.client.get(reverse("finance_cash_flow")).status_code, 200)
        self.assertEqual(self.count(2028), 12)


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
