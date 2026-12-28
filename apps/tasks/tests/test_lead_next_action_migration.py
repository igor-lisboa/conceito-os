"""The data migration that makes each lead's next action a task (CRM-018, D-131 answer 8B, 2026-12-28).

Claude's calls: the owner is the lead's owner, else the organization's first owner; a lead with no date gets a task
with no date; anonymized leads are skipped. The lead's own next-action fields stay as they are.
"""

import datetime as dt
import importlib

from django.apps import apps as global_apps
from django.test import TestCase
from django.utils import timezone

from apps.accounts.roles import Role
from apps.core.testing import make_membership, make_organization, make_owner
from apps.crm.models import Lead
from apps.tasks.models import Task

migration = importlib.import_module("apps.tasks.migrations.0008_lead_next_action_tasks")
DAY = dt.date(2027, 1, 15)


class LeadNextActionTaskTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")

    def run_migration(self):
        migration.lead_next_actions_to_tasks(global_apps, None)

    def lead(self, name, **fields):
        return Lead.objects.create(organization=self.agency, name=name, **fields)

    def test_a_lead_with_a_next_action_gets_one_task_linked_to_it_with_its_date(self):
        lead = self.lead("Clínica Sol", next_action="Ligar para confirmar", next_action_date=DAY)

        self.run_migration()

        task = Task.objects.get(lead=lead)
        self.assertEqual(task.title, "Ligar para confirmar")
        self.assertEqual(task.due_date, DAY)
        self.assertEqual(task.organization_id, self.agency.pk)
        self.assertIsNone(task.client_id)

    def test_the_task_goes_to_the_lead_owner_when_there_is_one(self):
        lead = self.lead("Clínica Sol", next_action="Enviar proposta", next_action_date=DAY, owner=self.creative)

        self.run_migration()

        self.assertEqual(Task.objects.get(lead=lead).owner_id, self.creative.user_id)

    def test_the_task_goes_to_the_organization_owner_when_the_lead_has_none(self):
        lead = self.lead("Clínica Sol", next_action="Enviar proposta", next_action_date=DAY)

        self.run_migration()

        self.assertEqual(Task.objects.get(lead=lead).owner_id, self.owner.user_id)

    def test_a_lead_with_no_date_gets_a_task_with_no_date(self):
        lead = self.lead("Clínica Sol", next_action="Ver retorno")

        self.run_migration()

        self.assertIsNone(Task.objects.get(lead=lead).due_date)

    def test_a_lead_without_a_next_action_gets_no_task(self):
        self.lead("Sem ação", next_action_date=DAY)

        self.run_migration()

        self.assertFalse(Task.objects.exists())

    def test_an_anonymized_lead_gets_no_task(self):
        self.lead("Anonimizado", next_action="Ligar", next_action_date=DAY, anonymized_at=timezone.now())

        self.run_migration()

        self.assertFalse(Task.objects.exists())

    def test_running_it_again_creates_no_second_task(self):
        lead = self.lead("Clínica Sol", next_action="Ligar", next_action_date=DAY)

        self.run_migration()
        self.run_migration()

        self.assertEqual(Task.all_objects.filter(lead=lead).count(), 1)

    def test_the_lead_keeps_its_own_next_action_fields(self):
        lead = self.lead("Clínica Sol", next_action="Ligar", next_action_date=DAY)

        self.run_migration()

        lead.refresh_from_db()
        self.assertEqual(lead.next_action, "Ligar")
        self.assertEqual(lead.next_action_date, DAY)
