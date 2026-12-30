"""Soft delete and restore of tasks (D-137; answer 13A of 2026-12-28).

Deleting a task keeps the record (deleted_at, deleted_by). A deleted task is hidden from the agenda, the lists,
counts and search. Owners and managers see the Deleted page and restore; a restore writes an audit event.
Claude's calls: deleting needs EDIT_CONTENT (as editing a task does); the Deleted page and restore need
APPROVE_INTERNAL (owners and account managers).
"""

import datetime as dt

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner
from apps.tasks.models import Task
from apps.tasks.queries import visible_tasks

DUE = dt.date(2026, 12, 29)
CALENDAR_MONTH = {"view": "month", "month": "2026-12"}


class SoftDeleteTaskTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="gerente")
        for membership in (self.creative, self.manager):
            ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=membership)
        self.task = Task.objects.create(
            organization=self.agency, client=self.bakery, title="Enviar orçamento",
            owner=self.owner.user, due_date=DUE,
        )

    def delete_as(self, membership):
        self.client.force_login(membership.user)
        return self.client.post(reverse("task_delete", args=[self.task.pk]))

    # CAL-037
    def test_deleting_keeps_the_record_with_who_and_when(self):
        self.delete_as(self.creative)

        row = Task.all_objects.get(pk=self.task.pk)
        self.assertIsNotNone(row.deleted_at)
        self.assertEqual(row.deleted_by_id, self.creative.user_id)
        self.assertTrue(AuditEvent.objects.filter(action="task.deleted", entity_id=self.task.pk).exists())

    def test_a_deleted_task_is_hidden_from_visible_tasks_the_calendar_and_its_edit_page(self):
        self.delete_as(self.creative)

        self.assertFalse(visible_tasks(self.owner).filter(pk=self.task.pk).exists())
        self.client.force_login(self.owner.user)
        self.assertNotContains(self.client.get(reverse("content_calendar"), CALENDAR_MONTH), "Enviar orçamento")
        self.assertEqual(self.client.get(reverse("task_edit", args=[self.task.pk])).status_code, 404)

    def test_a_deleted_task_is_not_ticked_or_counted_on_the_dashboard(self):
        self.delete_as(self.creative)
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("home"))

        self.assertNotContains(response, "Enviar orçamento")

    def test_the_deleted_page_is_for_owners_and_managers_only(self):
        self.delete_as(self.creative)

        self.client.force_login(self.owner.user)
        self.assertContains(self.client.get(reverse("task_deleted")), "Enviar orçamento")
        self.client.force_login(self.manager.user)
        self.assertContains(self.client.get(reverse("task_deleted")), "Enviar orçamento")
        self.client.force_login(self.creative.user)
        self.assertEqual(self.client.get(reverse("task_deleted")).status_code, 403)

    def test_the_manager_restores_the_task_and_it_is_live_again(self):
        self.delete_as(self.creative)
        self.client.force_login(self.manager.user)

        response = self.client.post(reverse("task_restore", args=[self.task.pk]))

        self.assertRedirects(response, reverse("task_deleted"), fetch_redirect_response=False)
        row = Task.objects.get(pk=self.task.pk)
        self.assertIsNone(row.deleted_at)
        self.assertIsNone(row.deleted_by_id)
        self.assertTrue(AuditEvent.objects.filter(action="task.restored", entity_id=self.task.pk).exists())

    def test_a_restored_canceled_task_stays_canceled(self):
        self.task.cancel(reason="post_deleted", details={"post_title": "Post"})
        self.delete_as(self.creative)
        self.client.force_login(self.owner.user)

        self.client.post(reverse("task_restore", args=[self.task.pk]))

        self.task.refresh_from_db()
        self.assertTrue(self.task.is_canceled)

    def test_a_creative_cannot_restore_a_task(self):
        self.delete_as(self.creative)
        self.client.force_login(self.creative.user)

        response = self.client.post(reverse("task_restore", args=[self.task.pk]))

        self.assertEqual(response.status_code, 403)
        self.assertIsNotNone(Task.all_objects.get(pk=self.task.pk).deleted_at)

    def test_a_creative_cannot_delete_a_task_of_a_client_they_cannot_see(self):
        other = Client.objects.create(organization=self.agency, name="Outra")
        hidden = Task.objects.create(organization=self.agency, client=other, title="Oculta", due_date=DUE)
        self.client.force_login(self.creative.user)

        response = self.client.post(reverse("task_delete", args=[hidden.pk]))

        self.assertEqual(response.status_code, 404)
        self.assertIsNone(Task.all_objects.get(pk=hidden.pk).deleted_at)

    def test_another_organization_cannot_restore_or_delete_a_task(self):
        other_agency = make_organization(name="Outra agência")
        outsider = make_owner(other_agency)
        self.delete_as(self.creative)
        self.client.force_login(outsider.user)

        self.assertEqual(self.client.post(reverse("task_restore", args=[self.task.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("task_delete", args=[self.task.pk])).status_code, 404)
        self.assertIsNotNone(Task.all_objects.get(pk=self.task.pk).deleted_at)

    def test_a_manager_who_cannot_see_a_client_does_not_see_its_deleted_task(self):
        self.delete_as(self.creative)
        stranger = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="outro-gerente")
        self.client.force_login(stranger.user)

        response = self.client.get(reverse("task_deleted"))

        self.assertNotContains(response, "Enviar orçamento")
