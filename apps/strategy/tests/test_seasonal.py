"""Seasonal dates: the catalogue, the choice per client and the days of preparation (CAL-007 to CAL-009, CAL-046)."""

import datetime as dt

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.exceptions import DomainError, Forbidden, NotFound
from apps.core.testing import make_membership, make_organization, make_owner
from apps.core.timezones import company_today
from apps.strategy import seasonal
from apps.strategy.models import AgencyDate, SeasonalPick
from apps.strategy.seasonal_dates import CATALOGUE, SEGMENTS, easter
from apps.tasks.models import Task

DATES = {date.key: date for date in CATALOGUE}


class CatalogueTests(SimpleTestCase):
    def test_movable_dates_against_years_whose_calendar_is_known(self):
        for key, year, day in (
            ("easter", 2024, dt.date(2024, 3, 31)), ("easter", 2025, dt.date(2025, 4, 20)),
            ("mothers_day", 2025, dt.date(2025, 5, 11)), ("fathers_day", 2025, dt.date(2025, 8, 10)),
            ("black_friday", 2024, dt.date(2024, 11, 29)), ("black_friday", 2025, dt.date(2025, 11, 28)),
        ):
            with self.subTest(key=key, year=year):
                self.assertEqual(DATES[key].day_in(year), day)

    def test_easter_is_always_a_sunday_inside_its_window(self):
        for year in range(2000, 2100):
            day = easter(year)
            self.assertEqual(day.weekday(), 6)
            self.assertTrue(dt.date(year, 3, 22) <= day <= dt.date(year, 4, 25))

    def test_every_date_has_a_source_and_known_lines_of_business(self):
        codes = {code for code, _label in SEGMENTS}
        for date in CATALOGUE:
            with self.subTest(date=date.key):
                self.assertTrue(date.source)
                self.assertTrue(date.source_url.startswith("https://") or date.key == "easter")
                self.assertLessEqual(set(date.segments), codes)
        self.assertEqual(len(DATES), len(CATALOGUE))


class SeasonalTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.creative = make_membership(self.agency, Role.CREATIVE, username="bia")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.creative)
        self.today = company_today(self.agency)
        self.year = self.today.year + 1

    # CAL-008
    def test_nothing_is_suggested_until_somebody_says_what_the_client_does(self):
        suggested, others = seasonal.suggestions(self.bakery, self.year)

        self.assertEqual(suggested, [])
        self.assertEqual(len(others), len(CATALOGUE))
        self.assertFalse(SeasonalPick.objects.exists())

    # CAL-008
    def test_only_the_dates_of_the_clients_line_of_business_are_suggested(self):
        seasonal.save_segments(self.creative, self.bakery, ["pets", "hack"])

        suggested, _others = seasonal.suggestions(self.bakery, self.year)

        self.assertEqual([row["key"] for row in suggested], ["vet"])
        self.assertEqual(seasonal.segments_of(self.bakery), ["pets"])

    def test_a_chosen_date_keeps_its_day_and_source_and_leaves_the_suggestions(self):
        chosen = seasonal.pick(self.creative, self.bakery, "mothers_day", self.year)
        seasonal.pick(self.creative, self.bakery, "mothers_day", self.year)

        self.assertEqual(SeasonalPick.objects.count(), 1)
        self.assertEqual((chosen.day.year, chosen.source), (self.year, "Decreto 21.366/1932"))
        _suggested, others = seasonal.suggestions(self.bakery, self.year)
        self.assertNotIn("mothers_day", [row["key"] for row in others])

    def test_a_past_or_unknown_date_is_refused(self):
        with self.assertRaises(DomainError):
            seasonal.pick(self.owner, self.bakery, "new_year", self.today.year - 1)
        with self.assertRaises(NotFound):
            seasonal.pick(self.owner, self.bakery, "nope", self.year)

    # CAL-009
    def test_the_tasks_follow_the_days_of_preparation_and_are_made_once(self):
        seasonal.save_lead_time(
            self.owner, {"planning": "40", "shooting": "0", "design": "20", "review": "10", "approval": "5"})
        chosen = seasonal.pick(self.creative, self.bakery, "christmas", self.year)

        seasonal.create_tasks(self.creative, self.bakery, chosen.pk)

        day = dt.date(self.year, 12, 25)
        self.assertEqual(
            list(Task.objects.order_by("due_date").values_list("tag", "due_date", "client")),
            [(tag, day - dt.timedelta(days=days), self.bakery.pk)
             for tag, days in (("planning", 40), ("art", 20), ("editing", 10), ("approval", 5))])
        with self.assertRaises(DomainError):
            seasonal.create_tasks(self.creative, self.bakery, chosen.pk)

    # CAL-009
    def test_a_stage_that_is_already_late_is_due_today(self):
        own = seasonal.add_agency_date(
            self.owner, name="Aniversário da loja", day=self.today + dt.timedelta(days=8), source="A cliente",
            segments=["food"])
        chosen = seasonal.pick(self.owner, self.bakery, str(own.pk), own.day.year)

        seasonal.create_tasks(self.owner, self.bakery, chosen.pk)

        self.assertEqual(Task.objects.filter(due_date__lt=self.today).count(), 0)
        self.assertEqual(Task.objects.filter(due_date=self.today).count(), 4)

    def test_the_stages_keep_their_order_and_their_limits(self):
        good = {"planning": "30", "shooting": "20", "design": "14", "review": "10", "approval": "7"}
        for change in ({"design": "25"}, {"approval": "-1"}, {"approval": "366"}, {"review": ""}):
            with self.subTest(change=change), self.assertRaises(DomainError):
                seasonal.save_lead_time(self.owner, {**good, **change})
        with self.assertRaises(Forbidden):
            seasonal.save_lead_time(self.creative, good)

    def test_an_agency_date_needs_a_source_and_stays_in_its_agency(self):
        with self.assertRaises(DomainError):
            seasonal.add_agency_date(self.owner, name="Feira", day=self.today, source=" ", segments=[])
        other = make_owner(make_organization("Outra"))
        own = seasonal.add_agency_date(other, name="Feira", day=self.today, source="Prefeitura", segments=[])

        self.assertNotIn("Feira", [row["name"] for row in seasonal.dates_of_year(self.agency, self.today.year)])
        with self.assertRaises(NotFound):
            seasonal.delete_agency_date(self.owner, own.pk)
        self.assertTrue(AgencyDate.objects.filter(pk=own.pk).exists())

    # SEC-017
    def test_a_client_the_person_cannot_see_does_not_exist(self):
        hidden = Client.objects.create(organization=self.agency, name="Clínica")
        with self.assertRaises(NotFound):
            seasonal.pick(self.creative, hidden, "christmas", self.year)
        self.client.force_login(self.creative.user)
        self.assertEqual(self.client.get(reverse("client_seasonal", args=[hidden.pk])).status_code, 404)

    def test_the_pages_show_the_source_and_the_calendar_shows_the_chosen_date(self):
        self.client.force_login(self.owner.user)
        page = reverse("client_seasonal", args=[self.bakery.pk])
        self.client.post(page, {"action": "pick", "key": "mothers_day", "year": self.year})

        self.assertContains(self.client.get(page), "Decreto 21.366/1932")
        self.assertContains(self.client.get(reverse("seasonal_dates") + f"?year={self.year}"), "Lei 14.759/2023")
        calendar = reverse("content_calendar") + f"?client={self.bakery.pk}&month={self.year}-05"
        self.assertContains(self.client.get(calendar), "Mother&#x27;s Day")

    def test_removing_a_date_keeps_the_tasks(self):
        chosen = seasonal.pick(self.owner, self.bakery, "christmas", self.year)
        seasonal.create_tasks(self.owner, self.bakery, chosen.pk)
        seasonal.remove_pick(self.owner, self.bakery, chosen.pk)

        self.assertFalse(SeasonalPick.objects.exists())
        self.assertEqual(Task.objects.count(), 5)
