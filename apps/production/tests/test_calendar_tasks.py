"""Tasks are not on the content calendar; they are in the team agenda (CAL-020, D-73 reverses CAL-012)."""

import datetime as dt

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client
from apps.core.testing import make_membership, make_organization, make_owner
from apps.tasks.models import Task

MONTH = "2030-03"


class CalendarTasksTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.padaria = Client.objects.create(organization=self.agency, name="Padaria")
        self.client.force_login(self.owner.user)

    def calendar(self, **params):
        return self.client.get(reverse("content_calendar"), {"month": MONTH, **params})

    def make_task(self, title, due, **extra):
        return Task.objects.create(
            organization=self.agency, title=title, due_date=due, client=self.padaria,
            created_by=self.owner.user, **extra,
        )

    def test_an_open_task_is_not_listed_on_the_calendar(self):
        self.make_task("Mandar briefing", dt.date(2030, 3, 14))

        self.assertNotContains(self.calendar(), "Mandar briefing")

    def test_a_done_or_overdue_task_is_not_listed_either(self):
        past = dt.date(2030, 3, 10)
        self.make_task("Feita", past, done_at=dt.datetime(2030, 3, 10, 12, 0, tzinfo=dt.UTC))
        self.make_task("Atrasada", past)

        response = self.calendar()

        self.assertNotContains(response, "Feita")
        self.assertNotContains(response, "Atrasada")

    def test_tasks_are_not_listed_in_the_week_or_five_day_views_either(self):
        self.make_task("Na semana", dt.date(2030, 3, 14))

        for params in ({"view": "week", "date": "2030-03-14"}, {"view": "five", "date": "2030-03-14"}):
            with self.subTest(view=params["view"]):
                self.assertNotContains(self.client.get(reverse("content_calendar"), params), "Na semana")

    def test_the_page_says_the_calendar_shows_pieces_only(self):
        response = self.calendar()

        self.assertContains(response, "The calendar shows pieces with a planned or scheduled date.")
        self.assertNotContains(response, "tasks with a due date")

    def test_the_tasks_page_still_works(self):
        # The tasks themselves keep working on their own page until the team agenda is built (DLV-050).
        self.make_task("Mandar briefing", dt.date(2030, 3, 14))

        self.assertEqual(self.client.get(reverse("task_list")).status_code, 200)

    def test_a_manager_does_not_see_a_task_of_a_client_they_cannot_see(self):
        manager = make_membership(self.agency, Role.ACCOUNT_MANAGER)
        self.make_task("Privada", dt.date(2030, 3, 14))
        self.client.force_login(manager.user)

        self.assertNotContains(self.calendar(), "Privada")
