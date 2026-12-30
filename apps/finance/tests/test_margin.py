"""Hours, cost of an hour, estimated margin and alerts (DLV-205; FIN-001, FIN-002, FIN-005, FIN-032 to FIN-035)."""

import datetime as dt
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.exceptions import DomainError, Forbidden, NotFound
from apps.core.testing import make_membership, make_organization, make_owner
from apps.finance import hours, margin
from apps.finance.models import FinanceCategory, FinanceEntry, TimeEntry
from apps.finance.overdue import send_overdue_alerts
from apps.finance.services import ensure_default_categories
from apps.notifications.models import Notification
from apps.production.models import Approval, ContentItem, ContentVersion

FIRST, LAST = dt.date(2026, 11, 1), dt.date(2026, 11, 30)
DAY = dt.date(2026, 11, 10)


class MarginBase(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.creative)
        ensure_default_categories(self.owner)

    def money(self, kind, amount, day=DAY, currency="BRL", **fields):
        category = FinanceCategory.objects.filter(organization=self.agency, type=kind).first()
        return FinanceEntry.objects.create(
            organization=self.agency, client=self.bakery, description="Mensalidade", type=kind, category=category,
            amount=Decimal(amount), due_date=day, currency=currency, **fields)

    def work(self, minutes, day=DAY, who=None):
        return TimeEntry.objects.create(
            organization=self.agency, client=self.bakery, membership=who or self.creative, day=day, minutes=minutes)

    def rate(self, amount, starts_on=FIRST):
        margin.set_rate(self.owner, self.creative.pk, amount=Decimal(amount), starts_on=starts_on)

    def row(self):
        return margin.month_margins(self.owner, FIRST, LAST)[0]


class MarginTests(MarginBase):
    # FIN-002, UC-12: 1000 - 200 - (90 min at 50 = 75) = 725, 72.5% rounds to 73
    def test_income_minus_expenses_minus_hours(self):
        self.money("income", "1000")
        self.money("expense", "200")
        self.money("income", "999", day=dt.date(2026, 12, 1))  # another month
        self.rate("50")
        self.work(90)

        row = self.row()

        self.assertEqual((row["hours_cost"], row["margin"], row["percent"]), (Decimal("75.00"), Decimal("725.00"), 73))

    def test_older_hours_keep_the_older_cost(self):
        self.money("income", "1000")
        self.rate("50")
        self.rate("100", starts_on=dt.date(2026, 11, 15))
        self.work(60, day=dt.date(2026, 11, 14))
        self.work(60, day=dt.date(2026, 11, 15))

        self.assertEqual(self.row()["hours_cost"], Decimal("150.00"))

    def test_without_a_cost_the_margin_is_not_known(self):
        self.money("income", "1000")
        self.work(60)

        row = self.row()

        self.assertEqual((row["margin"], row["percent"], row["reason"]), (None, None, margin.NO_RATE))

    def test_two_currencies_are_never_added(self):
        self.money("income", "1000")
        self.money("expense", "10", currency="USD")

        self.assertEqual((self.row()["margin"], self.row()["reason"]), (None, margin.MORE_THAN_ONE_CURRENCY))

    def test_no_income_has_no_percentage(self):
        self.money("expense", "10")

        self.assertEqual((self.row()["margin"], self.row()["percent"]), (Decimal("-10.00"), None))


class AlertTests(MarginBase):
    def scope(self, **limits):
        margin.save_scope(self.owner, self.bakery, **{
            "minimum_margin": "", "monthly_hours": "", "revisions_per_post": "", **limits})

    def test_there_is_no_alert_without_a_limit(self):
        self.money("income", "100")
        self.money("expense", "99")
        self.assertEqual(self.row()["alerts"], [])
        self.scope()
        self.assertEqual(self.row()["alerts"], [])

    def test_low_margin_and_hours_alert_only_past_the_limit(self):
        self.money("income", "100")
        self.money("expense", "70")
        self.rate("0.01")
        self.work(60)
        self.scope(minimum_margin="30", monthly_hours="1")
        self.assertEqual(self.row()["alerts"], [])

        self.scope(minimum_margin="31", monthly_hours="0")

        self.assertEqual(self.row()["alerts"], ["low_margin", "over_hours"])

    def test_revisions_count_what_the_client_sent_back_on_each_post(self):
        post = ContentItem.objects.create(organization=self.agency, client=self.bakery, title="Pão")
        version = ContentVersion.objects.create(organization=self.agency, content=post, number=1)
        for stage in ("client", "client", "internal"):
            approval = Approval.objects.create(
                organization=self.agency, content=post, version=version, stage=stage, decision="changes_requested")
            Approval.objects.filter(pk=approval.pk).update(created_at=dt.datetime(2026, 11, 10, 15, tzinfo=dt.UTC))
        self.scope(revisions_per_post="2")
        self.assertEqual((self.row()["revisions"][0]["count"], self.row()["alerts"]), (2, []))

        self.scope(revisions_per_post="1")

        self.assertEqual(self.row()["alerts"], ["over_revisions"])

    def test_a_limit_is_a_whole_number(self):
        for bad in ("-1", "abc", "101", "1.5"):
            with self.assertRaises(DomainError):
                self.scope(minimum_margin=bad)


class HoursTests(MarginBase):
    def add(self, who=None, **changes):
        data = {"client_pk": self.bakery.pk, "day": DAY, "hours": "1", "minutes": "30", **changes}
        return hours.add(who or self.creative, **data)

    def test_a_person_records_and_deletes_only_their_own(self):
        mine, hers = self.add(), self.add(self.owner)
        self.assertEqual(mine.minutes, 90)
        self.assertEqual(list(hours.my_hours(self.creative, FIRST, LAST)), [mine])

        with self.assertRaises(NotFound):
            hours.delete(self.creative, hers.pk)
        hours.delete(self.creative, mine.pk)

        self.assertFalse(hours.my_hours(self.creative, FIRST, LAST).exists())
        self.assertTrue(TimeEntry.all_objects.filter(pk=mine.pk).exists())

    def test_impossible_times_days_and_clients_are_refused(self):
        hidden = Client.objects.create(organization=self.agency, name="Clínica")
        for bad in ({"hours": "0", "minutes": "0"}, {"minutes": "60"}, {"hours": "25"}, {"hours": "-1"}, {"hours": "x"},
                    {"day": None}, {"day": dt.date(2999, 1, 1)}, {"client_pk": hidden.pk}, {"client_pk": "x"}):
            with self.assertRaises(DomainError, msg=bad):
                self.add(**bad)
        self.add(hours="20", minutes="0")
        with self.assertRaisesMessage(DomainError, "more than 24 hours"):
            self.add(hours="5", minutes="0")

    def test_a_client_person_has_no_hours_page(self):
        contact = make_membership(self.agency, Role.CLIENT, username="contato")
        with self.assertRaises(Forbidden):
            self.add(contact)
        self.client.force_login(contact.user)
        self.assertEqual(self.client.get(reverse("my_hours")).status_code, 403)


class AccessTests(MarginBase):
    # FIN-007
    def test_only_the_owner_sees_costs_and_margin(self):
        manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="gerente")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=manager)
        for person in (manager, self.creative):
            self.client.force_login(person.user)
            for url in (reverse("finance_margin"), reverse("finance_rates"), reverse("finance_invoices"),
                        reverse("finance_client_margin", args=[self.bakery.pk])):
                self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_another_company_finds_nothing(self):
        other = make_membership(make_organization("Outra"), Role.OWNER, username="outra")
        with self.assertRaises(NotFound):
            margin.set_rate(other, self.creative.pk, amount=Decimal(1), starts_on=DAY)
        with self.assertRaises(NotFound):
            margin.save_scope(other, self.bakery, minimum_margin="", monthly_hours="", revisions_per_post="")
        self.assertEqual(margin.month_margins(other, FIRST, LAST), [])

    def test_the_pages_show_nd_and_the_reason(self):
        self.money("income", "1000")
        self.work(60)
        self.client.force_login(self.owner.user)

        for url in (reverse("finance_margin"), reverse("finance_client_margin", args=[self.bakery.pk])):
            page = self.client.get(url, {"month": "2026-11"})
            self.assertContains(page, "N/D")
            self.assertContains(page, "R$ 1.000,00")
        self.assertContains(self.client.get(reverse("finance_rates")), "N/D")


class OverdueAlertTests(MarginBase):
    # FIN-005, FIN-035
    def test_the_owners_hear_once_without_the_amount(self):
        self.money("income", "1234", day=DAY)
        self.money("income", "1", day=DAY + dt.timedelta(days=1))  # due today
        self.money("income", "1", status="paid")
        self.money("expense", "1")
        self.money("income", "1", day=DAY - dt.timedelta(days=8))

        for _run in range(2):
            send_overdue_alerts(today=DAY + dt.timedelta(days=1))

        alert = Notification.objects.get(kind="entry_overdue")
        self.assertEqual(alert.recipient, self.owner.user)
        self.assertIn("Padaria", alert.message)
        self.assertNotIn("1234", alert.message)

    def test_a_new_due_date_that_passes_is_told_again(self):
        entry = self.money("income", "10")
        send_overdue_alerts(today=DAY + dt.timedelta(days=1))
        FinanceEntry.objects.filter(pk=entry.pk).update(due_date=DAY + dt.timedelta(days=3))

        self.assertEqual(send_overdue_alerts(today=DAY + dt.timedelta(days=4)), 1)
