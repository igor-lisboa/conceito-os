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

    def agenda(self, **params):
        return self.client.get(reverse("task_list"), {"month": MONTH, **params})

    def row_titles(self, response):
        return {
            row["label"]: {cell["date"].day: [t.title for t in cell["tasks"]] for cell in row["cells"] if cell["tasks"]}
            for row in response.context["rows"]
        }

    def week_titles(self, response):
        return {cell["date"]: [t.title for t in cell["tasks"]]
                for week in response.context["weeks"] for cell in week if cell["tasks"]}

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

    # Views (CAL-024, CAL-025)

    def test_people_by_days_puts_each_task_in_its_persons_row_and_day(self):
        self.make_task("Foto", owner=self.ana.user, tag="capture")
        self.make_task("Sem dona", owner=None, due=dt.date(2030, 3, 15))

        response = self.agenda(view="people")

        rows = self.row_titles(response)
        self.assertEqual(rows[self.ana.user.username], {14: ["Foto"]})
        self.assertEqual(rows[None], {15: ["Sem dona"]})

    def test_the_people_view_lists_every_team_member_and_no_one(self):
        response = self.agenda(view="people")

        labels = [row["label"] for row in response.context["rows"]]
        self.assertIn(self.ana.user.username, labels)
        self.assertIn(self.owner.user.username, labels)
        self.assertIsNone(labels[-1])

    def test_a_person_filter_keeps_only_that_persons_row_and_tasks(self):
        self.make_task("Da Ana", owner=self.ana.user)
        self.make_task("Do dono", owner=self.owner.user)

        response = self.agenda(view="people", owner=str(self.ana.user.pk))

        labels = [row["label"] for row in response.context["rows"]]
        self.assertEqual(labels, [self.ana.user.username])
        self.assertEqual(self.shown_titles(response), {"Da Ana"})

    def shown_titles(self, response):
        return {task.title for row in response.context["rows"] for cell in row["cells"] for task in cell["tasks"]}

    def test_the_no_one_filter_shows_only_tasks_without_a_person(self):
        self.make_task("Com dona", owner=self.ana.user)
        self.make_task("Sem dona", owner=None)

        response = self.agenda(view="people", owner="none")

        self.assertEqual(self.shown_titles(response), {"Sem dona"})
        self.assertEqual([row["label"] for row in response.context["rows"]], [None])

    def test_a_client_filter_keeps_only_that_clients_tasks(self):
        self.make_task("Padaria", client=self.bakery)
        self.make_task("Loja", client=self.shop)

        response = self.agenda(view="people", client=self.bakery.pk)

        self.assertEqual(self.shown_titles(response), {"Padaria"})

    def test_the_month_view_shows_tasks_on_their_day_only(self):
        self.make_task("Dia 14", due=dt.date(2030, 3, 14))
        self.make_task("Abril", due=dt.date(2030, 4, 2))

        response = self.agenda(view="month")

        titles = self.week_titles(response)
        self.assertEqual(titles[dt.date(2030, 3, 14)], ["Dia 14"])
        self.assertNotIn("Abril", {t for ts in titles.values() for t in ts})

    def test_a_person_filter_on_the_month_view_is_applied(self):
        self.make_task("Da Ana", owner=self.ana.user, due=dt.date(2030, 3, 14))
        self.make_task("Do dono", owner=self.owner.user, due=dt.date(2030, 3, 14))

        response = self.agenda(view="month", owner=str(self.ana.user.pk))

        self.assertEqual({t for ts in self.week_titles(response).values() for t in ts}, {"Da Ana"})

    def test_the_default_view_is_by_person(self):
        self.assertEqual(self.agenda().context["view"], "people")

    # Undated tasks (CAL-028) and the done tick (CAL-027)

    def test_an_undated_task_is_listed_under_no_date_and_not_in_the_grid(self):
        self.make_task("Sem data", due=None)

        response = self.agenda(view="month")

        self.assertEqual([t.title for t in response.context["undated"]], ["Sem data"])
        self.assertNotIn("Sem data", {t for ts in self.week_titles(response).values() for t in ts})
        self.assertContains(response, "No date")

    def test_an_old_task_without_a_tag_still_shows_and_can_be_ticked(self):
        task = self.make_task("Antiga", tag="")

        response = self.agenda()
        self.client.post(reverse("task_toggle", args=[task.pk]), {"next": reverse("task_list")})

        self.assertContains(response, "Antiga")
        task.refresh_from_db()
        self.assertTrue(task.is_done)

    def test_the_done_tick_returns_to_the_same_agenda_view(self):
        task = self.make_task("Tick")
        back = reverse("task_list") + "?view=month&month=2030-03"

        response = self.client.post(reverse("task_toggle", args=[task.pk]), {"next": back})

        self.assertRedirects(response, back)

    def test_a_done_tick_never_redirects_to_another_site(self):
        task = self.make_task("Externo")

        response = self.client.post(reverse("task_toggle", args=[task.pk]), {"next": "https://evil.example/"})

        self.assertRedirects(response, reverse("task_list"))

    # Scope and states (CAL-026, CAL-030)

    def test_a_manager_sees_only_their_clients_tasks_in_the_agenda(self):
        self.make_task("Da loja", client=self.shop)
        self.client.force_login(self.manager.user)

        self.assertNotContains(self.agenda(view="people"), "Da loja")

    def test_a_person_from_another_organization_cannot_be_used_as_a_filter(self):
        outsider = make_owner(make_organization("Outra agência"))
        self.make_task("Minha agência")

        response = self.agenda(view="people", owner=str(outsider.user.pk))

        self.assertNotContains(response, outsider.user.username)
        self.assertIn("Minha agência", self.shown_titles(response))

    def test_an_empty_month_says_so_and_offers_a_new_task(self):
        response = self.agenda(view="month", month="1999-01")

        self.assertContains(response, "No tasks this month")
        self.assertContains(response, reverse("task_create"))

    def test_the_mine_filter_still_means_my_tasks(self):
        self.make_task("Minha", owner=self.owner.user)
        self.make_task("Dela", owner=self.ana.user)

        response = self.client.get(reverse("task_list"), {"mine": "1"})

        self.assertEqual({t.title for t in response.context["tasks"]}, {"Minha"})
