"""Finance entries (DLV-071; FIN-007, FIN-010 to FIN-013, FIN-023, FIN-024, FIN-027, FIN-028, FIN-029)."""

from datetime import date, timedelta
from decimal import Decimal
from unittest import mock

from django.test import TestCase
from django.urls import reverse

from apps.clients.services import create_client
from apps.core.exceptions import DomainError, Forbidden, NotFound
from apps.core.models import AuditEvent
from apps.core.testing import make_organization, make_owner
from apps.core.timezones import company_today
from apps.finance import entries, services
from apps.finance.models import CategoryType, EntryStatus, FinanceCategory, FinanceEntry
from apps.finance.money import format_brl, parse_amount

from .test_categories import CategoryBase


class MoneyTests(TestCase):
    def test_typed_amounts_are_read_in_pt_br(self):
        cases = {
            "1234,56": Decimal("1234.56"),
            "1.234,56": Decimal("1234.56"),
            "R$ 1.234,56": Decimal("1234.56"),
            "1234": Decimal("1234.00"),
            "1.234": Decimal("1234.00"),
            "12,5": Decimal("12.50"),
            "0,01": Decimal("0.01"),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_amount(text), expected)

    def test_a_dot_with_two_digits_is_refused_not_read_as_cents(self):
        for text in ("12.5", "1,234", "abc", "1.23,4", "1,2,3"):
            with self.subTest(text=text), self.assertRaises(DomainError):
                parse_amount(text)

    def test_empty_zero_and_negative_are_refused(self):
        with self.assertRaisesMessage(DomainError, "Enter the amount."):
            parse_amount("  ")
        with self.assertRaisesMessage(DomainError, "The amount must be above zero."):
            parse_amount("0,00")
        with self.assertRaises(DomainError):
            parse_amount("-5")

    def test_amounts_show_in_reais_with_a_decimal_comma(self):
        self.assertEqual(format_brl(Decimal("1234.5")), "R$ 1.234,50")
        self.assertEqual(format_brl(Decimal("0")), "R$ 0,00")
        self.assertEqual(format_brl(Decimal("-12.3")), "-R$ 12,30")
        self.assertEqual(format_brl(Decimal("1234567.89")), "R$ 1.234.567,89")


class EntryBase(CategoryBase):
    def setUp(self):
        super().setUp()
        self.income = FinanceCategory.objects.get(name="Caixa")
        self.expense = FinanceCategory.objects.get(name="Impostos")
        self.today = company_today(self.agency)

    def new(self, **overrides):
        values = {
            "description": "Mensalidade Clínica",
            "entry_type": CategoryType.INCOME.value,
            "category_pk": self.income.pk,
            "amount": Decimal("1500.00"),
            "due_date": self.today + timedelta(days=5),
        }
        values.update(overrides)
        return entries.create_entry(self.owner, **values)


class CreateEntryTests(EntryBase):
    def test_a_new_entry_is_pending_and_audited_with_ids_not_text(self):
        entry = self.new(notes="Segredo do contrato")

        self.assertEqual(entry.status, EntryStatus.PENDING.value)
        self.assertIsNone(entry.paid_at)
        event = AuditEvent.objects.get(action="finance.entry_created")
        self.assertNotIn("Mensalidade", str(event.metadata))
        self.assertNotIn("Segredo", str(event.metadata))

    def test_a_paid_entry_records_the_paid_date_typed_or_today(self):
        entry = self.new(status=EntryStatus.PAID.value, paid_on=date(2026, 12, 10))

        self.assertEqual(entry.paid_at.astimezone(entry.paid_at.tzinfo).date(), date(2026, 12, 10))

    def test_an_income_category_cannot_be_used_on_an_expense(self):
        with self.assertRaisesMessage(DomainError, "The category does not match the type of the entry."):
            self.new(entry_type=CategoryType.EXPENSE.value, category_pk=self.income.pk)

    def test_an_archived_category_is_refused_for_a_new_entry(self):
        services.archive_category(self.owner, self.income.pk)

        with self.assertRaisesMessage(DomainError, "This category is archived and cannot be used for new entries."):
            self.new()

    def test_a_zero_amount_and_an_empty_description_are_refused(self):
        with self.assertRaisesMessage(DomainError, "The amount must be above zero."):
            self.new(amount=Decimal("0"))
        with self.assertRaisesMessage(DomainError, "Enter a description."):
            self.new(description="  ")

    def test_a_client_of_another_organization_is_refused(self):
        other_agency = make_organization("Outra Agência")
        other_client = create_client(make_owner(other_agency), name="Cliente de fora")

        with self.assertRaisesMessage(DomainError, "Choose a client of this agency."):
            self.new(client_pk=other_client.pk)

    def test_the_manager_with_crm_access_cannot_create(self):
        with self.assertRaises(Forbidden):
            entries.create_entry(
                self.manager, description="x", entry_type="income", category_pk=self.income.pk,
                amount=Decimal("1"), due_date=self.today,
            )


class UpdateAndStatusTests(EntryBase):
    def test_an_edit_is_audited_with_the_changed_field_names_only(self):
        entry = self.new()

        entries.update_entry(
            self.owner, entry, description="Mensalidade nova", entry_type="income",
            category_pk=self.income.pk, amount=Decimal("1600.00"), due_date=entry.due_date,
        )

        event = AuditEvent.objects.get(action="finance.entry_updated")
        self.assertEqual(event.metadata, {"changed": ["amount", "description"]})

    def test_an_archived_category_stays_on_an_old_entry_until_it_is_changed(self):
        entry = self.new()
        services.archive_category(self.owner, self.income.pk)

        entries.update_entry(
            self.owner, entry, description=entry.description, entry_type="income",
            category_pk=self.income.pk, amount=Decimal("1500"), due_date=entry.due_date,
        )

        entry.refresh_from_db()
        self.assertEqual(entry.category_id, self.income.pk)

    def test_changing_the_type_without_the_category_is_refused(self):
        entry = self.new()

        with self.assertRaisesMessage(DomainError, "The category does not match the type of the entry."):
            entries.update_entry(
                self.owner, entry, description=entry.description, entry_type="expense",
                category_pk=self.income.pk, amount=Decimal("1500"), due_date=entry.due_date,
            )

    def test_a_paid_entry_keeps_its_paid_date_when_it_is_edited(self):
        entry = self.new(status=EntryStatus.PAID.value, paid_on=date(2026, 12, 3))
        before = entry.paid_at

        entries.update_entry(
            self.owner, entry, description="Outra descrição", entry_type="income",
            category_pk=self.income.pk, amount=Decimal("1500"), due_date=entry.due_date,
            status=EntryStatus.PAID.value,
        )

        entry.refresh_from_db()
        self.assertEqual(entry.paid_at, before)

    def test_marking_paid_and_back_pending_is_audited_and_clears_the_paid_date(self):
        entry = self.new()

        entries.set_status(self.owner, entry.pk, EntryStatus.PAID.value)
        paid = FinanceEntry.objects.get(pk=entry.pk)
        self.assertIsNotNone(paid.paid_at)
        entries.set_status(self.owner, entry.pk, EntryStatus.PENDING.value)

        back = FinanceEntry.objects.get(pk=entry.pk)
        self.assertIsNone(back.paid_at)
        events = AuditEvent.objects.filter(action="finance.entry_status_changed").order_by("created_at")
        self.assertEqual([e.metadata for e in events], [{"from": "pending", "to": "paid"},
                                                        {"from": "paid", "to": "pending"}])

    def test_a_status_that_does_not_change_is_not_audited(self):
        entry = self.new()

        entries.set_status(self.owner, entry.pk, EntryStatus.PENDING.value)

        self.assertFalse(AuditEvent.objects.filter(action="finance.entry_status_changed").exists())

    def test_delete_is_a_soft_delete_and_audited(self):
        entry = self.new()

        entries.delete_entry(self.owner, entry.pk)

        self.assertFalse(FinanceEntry.objects.filter(pk=entry.pk).exists())
        self.assertTrue(FinanceEntry.all_objects.filter(pk=entry.pk).exists())
        self.assertTrue(AuditEvent.objects.filter(action="finance.entry_deleted").exists())

    def test_another_organizations_entry_is_not_found(self):
        entry = self.new()
        outsider = make_owner(make_organization("Outra Agência"))

        with self.assertRaises(NotFound):
            entries.set_status(outsider, entry.pk, EntryStatus.PAID.value)


class OverdueAndTotalsTests(EntryBase):
    def test_a_pending_entry_before_today_is_overdue_and_a_paid_one_never_is(self):
        late = self.new(due_date=self.today - timedelta(days=1))
        paid_late = self.new(due_date=self.today - timedelta(days=1), status=EntryStatus.PAID.value,
                             paid_on=self.today)
        due_today = self.new(due_date=self.today)

        first, last = entries.month_bounds(self.today.year, self.today.month)
        rows = {e.pk: e for e in entries.month_entries(self.owner, first, last)}

        self.assertTrue(rows[late.pk].overdue)
        self.assertFalse(rows[paid_late.pk].overdue)
        self.assertFalse(rows[due_today.pk].overdue)

    def test_overdue_follows_the_company_date_not_the_server_date(self):
        # FIN-013: the date is the organization's; a mocked company date proves the rule uses it
        self.new(due_date=date(2026, 12, 14))
        first, last = entries.month_bounds(2026, 12)
        with mock.patch("apps.finance.entries.company_today", return_value=date(2026, 12, 15)):
            overdue = entries.month_entries(self.owner, first, last, status_filter="overdue")
        with mock.patch("apps.finance.entries.company_today", return_value=date(2026, 12, 14)):
            not_yet = entries.month_entries(self.owner, first, last, status_filter="overdue")

        self.assertEqual(len(overdue), 1)
        self.assertEqual(not_yet, [])

    def test_realized_counts_paid_only_and_forecast_counts_paid_and_pending(self):
        first, last = entries.month_bounds(2026, 12)
        self.new(amount=Decimal("1000"), due_date=date(2026, 12, 5), status=EntryStatus.PAID.value,
                 paid_on=date(2026, 12, 5))
        self.new(amount=Decimal("500"), due_date=date(2026, 12, 20))  # pending
        self.new(amount=Decimal("300"), entry_type="expense", category_pk=self.expense.pk,
                 due_date=date(2026, 12, 9),
                 status=EntryStatus.PAID.value, paid_on=date(2026, 12, 9))
        self.new(amount=Decimal("100"), entry_type="expense", category_pk=self.expense.pk, due_date=date(2026, 12, 28))
        self.new(amount=Decimal("999"), due_date=date(2027, 1, 2))  # another month, not counted

        totals = entries.month_totals(self.owner, first, last)

        self.assertEqual(totals["realized"], {"income": Decimal("1000.00"), "expense": Decimal("300.00")})
        self.assertEqual(totals["forecast"], {"income": Decimal("1500.00"), "expense": Decimal("400.00")})

    def test_the_month_list_filters_by_status(self):
        first, last = entries.month_bounds(2026, 12)
        self.new(due_date=date(2026, 12, 2), status=EntryStatus.PAID.value, paid_on=date(2026, 12, 2))
        self.new(due_date=date(2026, 12, 3))

        self.assertEqual(len(entries.month_entries(self.owner, first, last, "all")), 2)
        self.assertEqual(len(entries.month_entries(self.owner, first, last, "paid")), 1)
        self.assertEqual(len(entries.month_entries(self.owner, first, last, "pending")), 1)


class EntryPermissionTests(EntryBase):
    def test_the_manager_creative_and_freelancer_get_403_on_every_entry_route(self):
        entry = self.new()
        for membership in (self.manager, self.creative, self.freelancer):
            self.client.force_login(membership.user)
            with self.subTest(membership=membership.role):
                self.assertEqual(self.client.get(reverse("finance_entries")).status_code, 403)
                self.assertEqual(self.client.get(reverse("finance_entry_create")).status_code, 403)
                self.assertEqual(self.client.get(reverse("finance_entry_edit", args=[entry.pk])).status_code, 403)
                self.assertEqual(self.client.post(reverse("finance_entry_delete", args=[entry.pk])).status_code, 403)
                self.assertEqual(
                    self.client.post(reverse("finance_entry_status", args=[entry.pk]), {"status": "paid"}).status_code,
                    403,
                )
        self.assertTrue(FinanceEntry.objects.filter(pk=entry.pk).exists())
        self.assertEqual(FinanceEntry.objects.get(pk=entry.pk).status, EntryStatus.PENDING.value)

    def test_another_organizations_entry_is_404_for_its_owner(self):
        entry = self.new()
        self.client.force_login(make_owner(make_organization("Outra Agência")).user)

        self.assertEqual(self.client.get(reverse("finance_entry_edit", args=[entry.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("finance_entry_delete", args=[entry.pk])).status_code, 404)


class EntryPageTests(EntryBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.owner.user)

    def post_form(self, **overrides):
        data = {
            "description": "Mensalidade Clínica",
            "entry_type": "income",
            "category": self.income.pk,
            "amount": "1.500,00",
            "due_date": "2026-12-20",
            "client": "",
            "status": "pending",
            "paid_on": "",
            "notes": "",
        }
        data.update(overrides)
        return self.client.post(reverse("finance_entry_create"), data)

    def test_the_empty_month_says_so_and_offers_a_new_entry(self):
        response = self.client.get(reverse("finance_entries"), {"month": "2026-12"})

        self.assertContains(response, "No entries this month")
        self.assertContains(response, reverse("finance_entry_create"))

    def test_creating_an_entry_through_the_form_stores_the_typed_amount(self):
        response = self.post_form()

        entry = FinanceEntry.objects.get(description="Mensalidade Clínica")
        self.assertEqual(entry.amount, Decimal("1500.00"))
        self.assertRedirects(response, f"{reverse('finance_entries')}?month=2026-12", fetch_redirect_response=False)

    def test_a_refused_save_keeps_what_was_typed_and_says_why(self):
        response = self.post_form(amount="12.5", description="Algo digitado")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Algo digitado")
        self.assertContains(response, "Enter an amount like 1.234,56.")
        self.assertFalse(FinanceEntry.objects.exists())

    def test_the_list_shows_amounts_in_reais_and_the_overdue_badge(self):
        self.new(amount=Decimal("1234.56"), due_date=date(2026, 12, 1))

        response = self.client.get(reverse("finance_entries"), {"month": "2026-12"})

        self.assertContains(response, "R$ 1.234,56")
        self.assertContains(response, "Overdue")

    def test_an_invalid_month_falls_back_to_the_current_month(self):
        response = self.client.get(reverse("finance_entries"), {"month": "2026-13"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["month_key"], _current_key(self.agency))

    def test_the_status_form_in_the_row_marks_an_entry_paid(self):
        entry = self.new(due_date=date(2026, 12, 20))

        self.client.post(reverse("finance_entry_status", args=[entry.pk]), {"status": "paid"})

        self.assertEqual(FinanceEntry.objects.get(pk=entry.pk).status, EntryStatus.PAID.value)

    def test_the_edit_page_is_prefilled_and_saves_changes(self):
        entry = self.new(due_date=date(2026, 12, 20))

        page = self.client.get(reverse("finance_entry_edit", args=[entry.pk]))
        self.assertContains(page, "Mensalidade Clínica")
        self.client.post(reverse("finance_entry_edit", args=[entry.pk]), {
            "description": "Mensalidade ajustada", "entry_type": "income", "category": self.income.pk,
            "amount": "2.000,00", "due_date": "2026-12-20", "client": "", "status": "pending", "paid_on": "",
            "notes": "",
        })

        entry.refresh_from_db()
        self.assertEqual((entry.description, entry.amount), ("Mensalidade ajustada", Decimal("2000.00")))

    def test_delete_removes_the_entry_from_the_list_and_keeps_the_row(self):
        entry = self.new(due_date=date(2026, 12, 20))

        self.client.post(reverse("finance_entry_delete", args=[entry.pk]))

        self.assertFalse(FinanceEntry.objects.filter(pk=entry.pk).exists())
        self.assertTrue(FinanceEntry.all_objects.filter(pk=entry.pk).exists())

    def test_no_password_field_on_the_entry_form(self):
        response = self.client.get(reverse("finance_entry_create"))

        self.assertNotContains(response, 'type="password"')


def _current_key(organization):
    today = company_today(organization)
    return f"{today.year:04d}-{today.month:02d}"


class CategoryFollowsTypeTests(EntryBase):
    """FIN-019: the form offers the categories of the chosen type (form-conditions.js reads these attributes)."""

    def test_each_category_says_its_type(self):
        self.client.force_login(self.owner.user)

        page = self.client.get(reverse("finance_entry_create"))

        self.assertContains(page, 'data-options-follow="entry_type"')
        for category in (self.income, self.expense):
            self.assertContains(
                page,
                f'<option value="{category.pk}" data-option-for="{category.type}">{category.name}</option>', html=True,
            )
