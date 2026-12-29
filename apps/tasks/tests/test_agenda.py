"""The team agenda, "Pauta" (DLV-050, CAL-021 to CAL-030, D-72, G-20).

A task has a title, a date, one person, an optional client, an optional tag and notes. The agenda shows
people by days and a month, filtered by person and client. Tasks from before the agenda keep working (CAL-028).
"""

import datetime as dt

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.testing import make_membership, make_organization, make_owner
from apps.tasks.models import Task, TaskTag

MONTH = "2030-03"


class AgendaTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.ana = make_membership(self.agency, Role.CREATIVE, username="ana-pauta")
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.shop = Client.objects.create(organization=self.agency, name="Loja")
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="gerente-pauta")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.manager)
        self.client.force_login(self.owner.user)

    def make_task(self, title, due=dt.date(2030, 3, 14), **extra):
        extra.setdefault("created_by", self.owner.user)
        return Task.objects.create(organization=self.agency, title=title, due_date=due, **extra)

    # Creating and editing (CAL-021, CAL-022)

    def test_a_task_needs_a_date(self):
        self.client.post(reverse("task_create"), {"title": "Sem data", "owner": self.ana.user.pk})

        self.assertFalse(Task.objects.filter(title="Sem data").exists())

    def test_the_person_defaults_to_whoever_creates_the_task(self):
        response = self.client.get(reverse("task_create"))

        self.assertEqual(response.context["form"].initial["owner"], self.owner.user)

    def test_a_task_saves_its_tag_and_notes(self):
        self.client.post(reverse("task_create"), {
            "title": "Fotos", "due_date": "2030-03-14", "owner": self.ana.user.pk,
            "tag": TaskTag.CAPTURE.value, "notes": "Levar o fundo branco",
        })

        task = Task.objects.get(title="Fotos")
        self.assertEqual(task.tag, "capture")
        self.assertEqual(task.notes, "Levar o fundo branco")

    def test_the_person_can_be_cleared(self):
        self.client.post(reverse("task_create"), {"title": "Sem responsável", "due_date": "2030-03-14", "owner": ""})

        self.assertIsNone(Task.objects.get(title="Sem responsável").owner)

    def test_an_unknown_tag_is_refused(self):
        self.client.post(reverse("task_create"), {"title": "Tag errada", "due_date": "2030-03-14", "tag": "x"})

        self.assertFalse(Task.objects.filter(title="Tag errada").exists())

    def test_there_are_exactly_six_fixed_tags(self):
        self.assertEqual(
            [tag.value for tag in TaskTag],
            ["planning", "art", "capture", "editing", "approval", "scheduling"],
        )

    def test_an_owner_can_edit_a_task(self):
        task = self.make_task("Antiga", due=dt.date(2030, 3, 14))

        response = self.client.post(reverse("task_edit", args=[task.pk]), {
            "title": "Nova", "due_date": "2030-03-20", "owner": self.ana.user.pk, "tag": "art", "notes": "",
        })

        self.assertEqual(response.status_code, 302)
        task.refresh_from_db()
        self.assertEqual((task.title, task.due_date, task.tag), ("Nova", dt.date(2030, 3, 20), "art"))

    def test_an_edit_cannot_remove_the_date(self):
        task = self.make_task("Com data")

        self.client.post(reverse("task_edit", args=[task.pk]), {"title": "Com data", "due_date": ""})

        task.refresh_from_db()
        self.assertEqual(task.due_date, dt.date(2030, 3, 14))

    def test_a_task_of_a_client_out_of_scope_cannot_be_edited(self):
        task = self.make_task("Da loja", client=self.shop)
        self.client.force_login(self.manager.user)

        self.assertEqual(self.client.get(reverse("task_edit", args=[task.pk])).status_code, 404)

    # The merged Agenda (D-133, Igor 2026-12-23): the calendar is the one place for tasks and posts.

    def test_the_old_agenda_address_opens_the_calendar(self):
        response = self.client.get(reverse("task_list"), {"month": MONTH})

        self.assertRedirects(
            response, reverse("content_calendar") + "?month=" + MONTH, fetch_redirect_response=False
        )

    def test_mine_becomes_the_person_filter_on_the_calendar(self):
        response = self.client.get(reverse("task_list"), {"mine": "1"})

        self.assertRedirects(
            response, reverse("content_calendar") + f"?assignee={self.owner.user.pk}", fetch_redirect_response=False
        )

    def test_a_task_without_a_date_is_listed_on_the_calendar(self):
        Task.objects.create(organization=self.agency, title="Ligar para a padaria", owner=self.owner.user)

        response = self.client.get(reverse("content_calendar"), {"client": "agency"})

        self.assertContains(response, "Tasks without a date")
        self.assertEqual([task.title for task in response.context["undated_tasks"]], ["Ligar para a padaria"])

    def test_the_done_tick_returns_to_the_calendar(self):
        task = self.make_task("Gravar", tag=TaskTag.PLANNING)

        response = self.client.post(
            reverse("task_toggle", args=[task.pk]), {"next": reverse("content_calendar") + "?month=" + MONTH}
        )

        self.assertRedirects(
            response, reverse("content_calendar") + "?month=" + MONTH, fetch_redirect_response=False
        )



class TaskFormLayoutTests(TestCase):
    """UXC-42: the task form is in three groups, with the expected date and the deadline side by side."""

    def setUp(self):
        self.agency = make_organization("Agência Sol")
        self.owner = make_owner(self.agency)
        self.client.force_login(self.owner.user)

    def test_the_form_has_three_groups_and_the_date_pair(self):
        response = self.client.get(reverse("task_create"))

        self.assertContains(response, 'class="task-group"', count=3)
        self.assertContains(response, "What needs doing")
        self.assertNotContains(response, "Where it belongs")  # D-167
        self.assertContains(response, 'class="task-dates"')
        self.assertContains(response, "The day the work is planned to be done.")
