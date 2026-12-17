"""The calendar shows pieces with a planned or scheduled date and tasks with a due date, each with its status."""

import datetime as dt

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.clients.models import Client
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.models import ContentItem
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

    def test_an_open_task_is_shown_on_its_due_day_with_its_status(self):
        self.make_task("Mandar briefing", dt.date(2030, 3, 14))

        response = self.calendar()

        self.assertContains(response, "Mandar briefing")
        self.assertContains(response, 'data-date="2030-03-14"')
        self.assertContains(response, "Open")

    def test_a_task_done_shows_as_done_and_one_past_due_as_overdue(self):
        # Relative to today, so the test does not depend on the date it runs.
        past = timezone.localdate() - dt.timedelta(days=10)
        self.make_task("Feito", past, done_at=timezone.now())
        self.make_task("Atrasada", past)
        month = past.strftime("%Y-%m")

        response = self.client.get(reverse("content_calendar"), {"month": month})

        self.assertContains(response, "Done")
        self.assertContains(response, "Overdue")

    def test_a_task_outside_the_month_is_not_shown(self):
        self.make_task("Abril", dt.date(2030, 4, 2))

        self.assertNotContains(self.calendar(), "Abril")

    def test_a_content_entry_shows_its_stage(self):
        piece = ContentItem.objects.create(
            organization=self.agency, client=self.padaria, title="Post planejado",
            content_format="static",
            planned_for=timezone.make_aware(dt.datetime(2030, 3, 10, 9, 0)), state="planned",
        )
        piece.assignees.add(self.owner.user)

        response = self.calendar()

        self.assertContains(response, "Post planejado")
        self.assertContains(response, "Planned")

    def test_a_network_filter_leaves_tasks_out(self):
        self.make_task("Sem canal", dt.date(2030, 3, 14))

        self.assertNotContains(self.calendar(network="instagram"), "Sem canal")

    def test_a_client_filter_keeps_the_client_tasks_and_drops_the_others(self):
        other = Client.objects.create(organization=self.agency, name="Loja")
        self.make_task("Da padaria", dt.date(2030, 3, 14))
        Task.objects.create(
            organization=self.agency, title="Da loja", due_date=dt.date(2030, 3, 14), client=other,
            created_by=self.owner.user,
        )

        response = self.calendar(client=self.padaria.pk)

        self.assertContains(response, "Da padaria")
        self.assertNotContains(response, "Da loja")

    def test_a_manager_does_not_see_a_task_of_a_client_they_cannot_see(self):
        manager = make_membership(self.agency, Role.ACCOUNT_MANAGER)
        self.make_task("Privada", dt.date(2030, 3, 14))
        self.client.force_login(manager.user)

        self.assertNotContains(self.calendar(), "Privada")

    def test_the_page_says_what_the_calendar_shows(self):
        response = self.calendar()

        self.assertContains(response, "tasks with a due date")
