"""A task can belong to a lead (UXC-15, D-131, CRM-018).

Answer 9B (Igor, 2026-12-28): the lead shows on a task to everyone who can see the task. Only people with CRM
access can link a lead on the task form (Claude's call) and open the lead page or filter the agenda by lead.
"""

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.testing import make_membership, make_organization, make_owner
from apps.crm.models import Lead
from apps.tasks.models import Task
from apps.tasks.queries import visible_tasks
from apps.tasks.views import TaskForm


class TaskLeadTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")
        self.lead = Lead.objects.create(organization=self.agency, name="Clínica Sol")
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.creative)
        self.task = Task.objects.create(
            organization=self.agency, client=self.bakery, title="Ligar para a clínica", owner=self.owner.user,
            due_date=timezone.localdate(), lead=self.lead, created_by=self.owner.user,
        )
        self.client.force_login(self.owner.user)

    def test_a_lead_task_is_visible_to_whoever_can_see_the_task(self):
        # CRM-018, answer 9B: the lead does not hide the task from people who can see its client.
        self.assertTrue(visible_tasks(self.owner).filter(pk=self.task.pk).exists())
        self.assertTrue(visible_tasks(self.creative).filter(pk=self.task.pk).exists())

    def test_a_lead_task_stays_hidden_from_people_who_cannot_see_its_client(self):
        self.task.client = None
        self.task.save(update_fields=["client"])

        self.assertFalse(visible_tasks(self.creative).filter(pk=self.task.pk).exists())

    def test_a_lead_task_without_a_client_shows_to_the_creative_it_was_given_to(self):
        """D-190: the CRM is closed to creatives, but nobody is given a task they cannot open."""
        Task.objects.filter(pk=self.task.pk).update(client=None, owner=self.creative.user)

        self.assertTrue(visible_tasks(self.creative).filter(pk=self.task.pk).exists())

    def test_the_task_form_offers_the_lead_to_crm_people_only(self):
        self.assertIn("lead", TaskForm(membership=self.owner).fields)
        self.assertNotIn("lead", TaskForm(membership=self.creative).fields)

    def test_the_task_page_carries_the_lead_for_crm_people_only_and_never_as_a_choice(self):
        # D-167: the lead comes from the lead page as a hidden value; it is not a list to choose from.
        response = self.client.get(reverse("task_create"), {"lead": str(self.lead.pk)})
        self.assertContains(response, f'<input type="hidden" name="lead" value="{self.lead.pk}"')
        self.assertNotContains(response, '<select name="lead"')
        self.assertContains(response, "Clínica Sol")

        self.client.force_login(self.creative.user)
        response = self.client.get(reverse("task_create"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'name="lead"')

    def test_the_lead_page_lists_its_open_tasks(self):
        response = self.client.get(reverse("lead_detail", args=[self.lead.pk]))

        self.assertContains(response, "Ligar para a clínica")
        self.assertContains(response, f"{reverse('task_create')}?lead={self.lead.pk}")

    def test_a_done_task_is_not_listed_as_open_on_the_lead_page(self):
        self.task.done_at = timezone.now()
        self.task.save(update_fields=["done_at"])

        response = self.client.get(reverse("lead_detail", args=[self.lead.pk]))

        self.assertEqual(list(response.context["open_tasks"]), [])

    def test_the_agenda_filter_by_lead_shows_its_tasks(self):
        response = self.client.get(reverse("content_calendar"), {"lead": str(self.lead.pk)})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ligar para a clínica")

    def test_the_task_page_prefills_the_lead_from_the_lead_page_link(self):
        response = self.client.get(reverse("task_create"), {"lead": str(self.lead.pk)})

        self.assertEqual(response.context["form"].initial["lead"], str(self.lead.pk))

    def test_a_creative_who_sees_the_task_sees_its_lead_on_the_task_page(self):
        self.client.force_login(self.creative.user)

        response = self.client.get(reverse("task_edit", args=[self.task.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Clínica Sol")
        self.assertNotContains(response, 'name="lead"')

    def test_a_creative_cannot_open_a_lead_task_of_a_client_they_cannot_see(self):
        self.task.client = None
        self.task.save(update_fields=["client"])
        self.client.force_login(self.creative.user)

        response = self.client.get(reverse("task_edit", args=[self.task.pk]))

        self.assertEqual(response.status_code, 404)
