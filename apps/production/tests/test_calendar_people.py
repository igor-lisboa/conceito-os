"""The people × days view of the calendar (CAL-024, Igor 2026-12-23 answer 2B).

One row per team member, one column per day of the month, days side by side and scrolling sideways. Each cell
lists that person's tasks due that day. A task with nobody on it goes to a "No person" row. Filters apply.
"""

import datetime as dt
import re

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client
from apps.core.testing import make_membership, make_organization, make_owner
from apps.tasks.models import Task

MONTH = "2030-03"
THURSDAY = dt.date(2030, 3, 14)  # printed as "Thu 14 Mar"


class PeopleViewTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")
        self.padaria = Client.objects.create(organization=self.agency, name="Padaria")
        self.client.force_login(self.owner.user)

    def people(self, **params):
        return self.client.get(reverse("content_calendar"), {"month": MONTH, "view": "people", **params})

    def row_for(self, response, name):
        html = response.content.decode()
        for block in re.findall(r"<tr>.*?</tr>", html, re.S):
            if f'scope="row">{name}<' in block:
                return block
        self.fail(f"no row for {name}")

    def make_task(self, title, owner, due=THURSDAY):
        return Task.objects.create(
            organization=self.agency, title=title, due_date=due, client=self.padaria,
            owner=owner.user if owner else None, created_by=self.owner.user,
        )

    def test_the_view_has_a_row_per_team_member_and_a_column_per_day(self):
        response = self.people()

        self.assertContains(response, 'people-grid"')
        self.row_for(response, "criativa")
        self.row_for(response, self.owner.user.username)
        self.assertContains(response, 'data-day="Fri 1 Mar"')
        self.assertContains(response, 'data-day="Sun 31 Mar"')

    def test_a_task_sits_on_its_person_and_its_day(self):
        self.make_task("Gravar vídeo", self.creative)

        row = self.row_for(self.people(), "criativa")

        cell = re.search(r'<td[^>]*data-day="Thu 14 Mar"[^>]*>(.*?)</td>', row, re.S)
        self.assertIsNotNone(cell)
        self.assertIn("Gravar vídeo", cell.group(1))
        self.assertIn("task-chip", cell.group(1))

    def test_a_task_of_someone_else_is_not_in_this_row(self):
        self.make_task("Aprovar roteiro", self.owner)

        row = self.row_for(self.people(), "criativa")

        self.assertNotIn("Aprovar roteiro", row)

    def test_a_task_with_nobody_on_it_goes_to_the_no_person_row(self):
        self.make_task("Sem responsável", None)

        response = self.people()

        self.assertContains(response, "Sem responsável")
        self.row_for(response, "No person")

    def test_the_person_filter_keeps_only_that_row(self):
        response = self.people(assignee=self.creative.user.pk)

        self.row_for(response, "criativa")
        self.assertNotContains(response, f'scope="row">{self.owner.user.username}<')

    def test_the_view_switcher_offers_people_and_keeps_the_month(self):
        response = self.people()

        self.assertContains(response, "view=people")
        self.assertContains(response, 'aria-current="page"')
