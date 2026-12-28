"""Tasks on the calendar (CAL-031, CAL-032, CAL-035, D-133; DLV-219).

Decided 2026-12-22 (D-133) and built here: the agenda and the calendar are one page. A task shows on its expected
date in every view (month, week, five days, four days), with its status, and it links to its edit page. This
reverses D-73 (CAL-020), which kept tasks off the calendar.
"""

import datetime as dt

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.planning import AGENCY_TASKS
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

    def test_an_open_task_is_listed_on_its_date_and_links_to_its_edit_page(self):
        task = self.make_task("Mandar briefing", dt.date(2030, 3, 14))

        response = self.calendar()

        self.assertContains(response, "Mandar briefing")
        self.assertContains(response, reverse("task_edit", args=[task.pk]))

    def test_the_contents_of_a_task_can_be_checked_on_the_calendar(self):
        # Igor, 2026-12-28: from the calendar the contents of a task are visible, not only its title (D-133).
        self.make_task("Mandar briefing", dt.date(2030, 3, 14), notes="Levar as fotos da loja", tag="")

        response = self.calendar()

        self.assertContains(response, "task-preview")
        self.assertContains(response, "Levar as fotos da loja")
        self.assertContains(response, "Padaria")

    def test_an_open_task_can_be_marked_done_from_the_agenda_and_the_day_pop_up(self):
        open_task = self.make_task("Aberta", dt.date(2030, 3, 14))
        done = self.make_task("Pronta", dt.date(2030, 3, 15), done_at=dt.datetime(2030, 3, 15, 9, 0, tzinfo=dt.UTC))

        response = self.calendar()

        # Once in the agenda's Details and once in the day pop-up (desktop), never for a done task.
        self.assertContains(response, reverse("task_toggle", args=[open_task.pk]), count=2)
        self.assertNotContains(response, reverse("task_toggle", args=[done.pk]))

    def test_an_open_task_in_the_people_grid_can_be_marked_done(self):
        open_task = self.make_task("Na grade", dt.date(2030, 3, 14))
        done = self.make_task(
            "Grade feita", dt.date(2030, 3, 15), done_at=dt.datetime(2030, 3, 15, 9, 0, tzinfo=dt.UTC),
        )

        response = self.calendar(view="people", client=self.padaria.pk)

        self.assertContains(response, 'class="people-task-tick"')
        self.assertContains(response, reverse("task_toggle", args=[open_task.pk]))
        self.assertNotContains(response, reverse("task_toggle", args=[done.pk]))

    def test_a_task_without_notes_or_owner_shows_n_d(self):
        self.make_task("Sem detalhes", dt.date(2030, 3, 14))

        response = self.calendar()

        self.assertContains(response, "task-preview")
        self.assertContains(response, "N/D")

    def test_an_agency_task_says_so_in_its_preview(self):
        Task.objects.create(organization=self.agency, title="Interna", due_date=dt.date(2030, 3, 14),
                            created_by=self.owner.user)

        response = self.calendar(client=AGENCY_TASKS)

        self.assertContains(response, "Agency task")

    def test_a_done_task_shows_as_done_and_an_overdue_one_as_overdue(self):
        # Overdue means before today, so this uses a month in the past.
        past = dt.date(2020, 3, 10)
        self.make_task("Feita", past, done_at=dt.datetime(2020, 3, 10, 12, 0, tzinfo=dt.UTC))
        self.make_task("Atrasada", past)

        response = self.calendar(month="2020-03")

        days = {day["date"]: day for week in response.context["weeks"] for day in week}
        statuses = {item.title: item.status_key for item in days[past]["items"]}
        self.assertEqual(statuses, {"Feita": "task-done", "Atrasada": "task-overdue"})

    def test_tasks_show_in_the_week_five_day_and_four_day_views(self):
        self.make_task("Na semana", dt.date(2030, 3, 14))

        for view in ("week", "five", "four"):
            with self.subTest(view=view):
                response = self.client.get(reverse("content_calendar"), {"view": view, "date": "2030-03-14"})
                self.assertContains(response, "Na semana")

    def test_the_four_day_view_shows_the_anchor_day_and_the_three_after(self):
        response = self.client.get(reverse("content_calendar"), {"view": "four", "date": "2030-03-14"})

        self.assertEqual(response.context["first"], dt.date(2030, 3, 14))
        self.assertEqual(response.context["last"], dt.date(2030, 3, 17))
        self.assertContains(response, "Four days")

    def test_a_task_of_a_client_they_cannot_see_is_not_listed(self):
        manager = make_membership(self.agency, Role.ACCOUNT_MANAGER)
        self.make_task("Privada", dt.date(2030, 3, 14))
        self.client.force_login(manager.user)

        self.assertNotContains(self.calendar(), "Privada")

    def test_the_client_filter_applies_to_tasks(self):
        other = Client.objects.create(organization=self.agency, name="Loja")
        self.make_task("Da padaria", dt.date(2030, 3, 14))
        Task.objects.create(organization=self.agency, title="Da loja", due_date=dt.date(2030, 3, 14),
                            client=other, created_by=self.owner.user)

        response = self.calendar(client=self.padaria.pk)

        self.assertContains(response, "Da padaria")
        self.assertNotContains(response, "Da loja")

    def test_with_one_client_that_client_is_the_filter_and_stays_in_the_url(self):
        # Only one client exists for this owner, so it is selected (D-133).
        response = self.calendar()

        self.assertEqual(response.context["filters"]["client"].value(), str(self.padaria.pk))

    def test_the_page_says_it_shows_pieces_and_tasks(self):
        response = self.calendar()

        self.assertContains(response, "tasks by their expected date")
        self.assertContains(response, "Task open")

    def test_the_tasks_page_still_works(self):
        # The separate agenda page stays until its own rework (DLV-219 leaves the navigation change open).
        self.make_task("Mandar briefing", dt.date(2030, 3, 14))

        self.assertRedirects(self.client.get(reverse("task_list")), reverse("content_calendar"),
                             fetch_redirect_response=False)

    def test_a_manager_with_access_sees_only_their_client_tasks(self):
        manager = make_membership(self.agency, Role.ACCOUNT_MANAGER)
        ClientAccess.objects.create(organization=self.agency, client=self.padaria, membership=manager)
        self.make_task("Dela", dt.date(2030, 3, 14))
        self.client.force_login(manager.user)

        self.assertContains(self.calendar(), "Dela")
