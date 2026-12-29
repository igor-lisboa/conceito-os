"""Tasks: follow-ups for a client or a piece (TD-06)."""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.testing import make_membership, make_organization, make_owner
from apps.tasks.models import Task


class TaskTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.clinic = Client.objects.create(organization=self.agency, name="Clínica")
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER)
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.manager)
        self.bakery_task = Task.objects.create(organization=self.agency, client=self.bakery, title="Cobrar fotos")
        self.clinic_task = Task.objects.create(organization=self.agency, client=self.clinic, title="Enviar contrato")
        self.agency_task = Task.objects.create(organization=self.agency, title="Revisar preços")

    def titles_for(self, user, scope):
        """Undated tasks shown for one scope: a client's pk, or "agency" for the agency's own tasks (UXC-39)."""
        self.client.force_login(user)
        query = {"client": str(scope)}
        return {task.title for task in self.client.get(reverse("content_calendar"), query).context["undated_tasks"]}

    def test_owner_sees_every_task_of_the_organization(self):
        seen = self.titles_for(self.owner.user, self.bakery.pk) | self.titles_for(self.owner.user, self.clinic.pk)
        seen |= self.titles_for(self.owner.user, "agency")
        self.assertEqual(seen, {"Cobrar fotos", "Enviar contrato", "Revisar preços"})

    def test_manager_sees_their_brands_and_the_agency_tasks(self):
        self.assertEqual(self.titles_for(self.manager.user, self.bakery.pk), {"Cobrar fotos"})
        self.assertEqual(self.titles_for(self.manager.user, "agency"), {"Revisar preços"})

    def test_a_client_the_manager_cannot_see_shows_no_tasks(self):
        self.assertEqual(self.titles_for(self.manager.user, self.clinic.pk), set())

    def test_creative_without_access_sees_no_brand_tasks(self):
        creative = make_membership(self.agency, Role.CREATIVE)
        self.assertEqual(self.titles_for(creative.user, self.bakery.pk), set())

    def test_a_creative_sees_the_agency_tasks(self):
        """D-190 (Igor, 1A): the tasks without a client are the whole team's; a freelancer keeps to their own."""
        creative = make_membership(self.agency, Role.CREATIVE)
        self.assertEqual(self.titles_for(creative.user, "agency"), {"Revisar preços"})
        freelancer = make_membership(self.agency, Role.FREELANCER, username="freela-agencia")
        self.assertEqual(self.titles_for(freelancer.user, "agency"), set())

    def test_no_client_chosen_loads_no_tasks_and_says_so(self):
        self.client.force_login(self.owner.user)
        response = self.client.get(reverse("content_calendar"), {"client": ""})

        self.assertEqual(response.context["undated_tasks"], [])
        self.assertTrue(response.context["needs_client"])
        self.assertContains(response, "Choose a client to open its calendar")
        self.assertContains(response, '<option value="agency">')

    def test_mine_filter_shows_only_tasks_owned_by_me(self):
        self.bakery_task.owner = self.manager.user
        self.bakery_task.save()
        self.client.force_login(self.manager.user)
        response = self.client.get(reverse("content_calendar"), {"assignee": self.manager.user.pk})
        self.assertEqual([task.title for task in response.context["undated_tasks"]], ["Cobrar fotos"])

    def test_creating_a_task_for_a_brand_in_scope(self):
        self.client.force_login(self.manager.user)
        self.client.post(
            reverse("task_create"),
            {"title": "Pedir aprovação", "client": self.bakery.pk, "due_date": "2026-12-01"},
        )
        task = Task.objects.get(title="Pedir aprovação")
        self.assertEqual(task.organization, self.agency)
        self.assertEqual(task.created_by, self.manager.user)

    def test_a_task_for_a_brand_out_of_scope_is_refused(self):
        self.client.force_login(self.manager.user)
        self.client.post(reverse("task_create"), {"title": "Invasão", "client": self.clinic.pk})
        self.assertFalse(Task.objects.filter(title="Invasão").exists())

    def test_marking_a_task_done_and_back(self):
        self.client.force_login(self.owner.user)
        self.client.post(reverse("task_toggle", args=[self.bakery_task.pk]))
        self.bakery_task.refresh_from_db()
        self.assertTrue(self.bakery_task.is_done)

        self.client.post(reverse("task_toggle", args=[self.bakery_task.pk]))
        self.bakery_task.refresh_from_db()
        self.assertFalse(self.bakery_task.is_done)

    def test_a_task_outside_scope_cannot_be_toggled(self):
        self.client.force_login(self.manager.user)
        response = self.client.post(reverse("task_toggle", args=[self.clinic_task.pk]))
        self.assertEqual(response.status_code, 404)
        self.clinic_task.refresh_from_db()
        self.assertFalse(self.clinic_task.is_done)
