"""Soft delete and restore of posts (DAT-007, D-137; answer 13A of 2026-12-28).

Anyone with edit rights deletes a post. It is hidden from every normal list, the calendar, the board and the
counts. Owners and managers (APPROVE_INTERNAL, Claude's call) see the Deleted page and restore a post, which
writes an audit event. A restored post does not reopen its canceled tasks.
"""

import datetime as dt

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.actors import actor_for
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.composition import build_content_service
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.models import ContentItem
from apps.production.tests.post_data import PLANNED_FOR
from apps.tasks.models import Task

TITLE = "Bolo de cenoura"
CALENDAR_MONTH = {"view": "month", "month": "2026-12"}


class SoftDeletePostTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="gerente")
        self.freelancer = make_membership(self.agency, Role.FREELANCER, username="freela")
        for membership in (self.creative, self.manager, self.freelancer):
            ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=membership)
        self.piece_id = build_content_service().create(
            actor_for(self.owner),
            client_id=self.bakery.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id, self.creative.user_id],
            planned_for=PLANNED_FOR,
            title=TITLE,
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Legenda", media_url=""),
        )
        self.open_task = Task.objects.create(
            organization=self.agency, client=self.bakery, title="Responder comentários",
            owner=self.owner.user, due_date=dt.date(2030, 5, 10), content_id=self.piece_id,
        )

    def delete_as(self, membership):
        self.client.force_login(membership.user)
        return self.client.post(reverse("content_delete", args=[self.piece_id]))

    def test_the_creative_who_can_edit_the_post_may_delete_it_and_the_record_stays(self):
        self.delete_as(self.creative)

        row = ContentItem.all_objects.get(pk=self.piece_id)
        self.assertIsNotNone(row.deleted_at)
        self.assertEqual(row.deleted_by_id, self.creative.user_id)
        self.assertTrue(AuditEvent.objects.filter(action="content.deleted", entity_id=self.piece_id).exists())

    def test_a_deleted_post_is_hidden_from_the_content_list_the_calendar_and_the_board(self):
        self.delete_as(self.owner)
        self.client.force_login(self.owner.user)

        self.assertNotContains(self.client.get(reverse("content_list")), TITLE)
        self.assertNotContains(self.client.get(reverse("content_calendar"), CALENDAR_MONTH), TITLE)
        self.assertNotContains(self.client.get(reverse("content_board")), TITLE)

    def test_the_deleted_post_is_not_counted_on_the_content_list(self):
        self.delete_as(self.owner)
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("content_list"))

        self.assertEqual(len(response.context["items"]), 0)

    def test_owner_and_account_manager_see_the_deleted_page_with_the_post(self):
        """PRO-058: owners and account managers see the Deleted posts page with the post."""
        self.delete_as(self.owner)

        for membership in (self.owner, self.manager):
            self.client.force_login(membership.user)
            response = self.client.get(reverse("content_deleted"))
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, TITLE)

    def test_creative_and_freelancer_get_the_forbidden_state_on_the_deleted_page(self):
        self.delete_as(self.owner)

        for membership in (self.creative, self.freelancer):
            self.client.force_login(membership.user)
            self.assertEqual(self.client.get(reverse("content_deleted")).status_code, 403)

    def test_the_content_list_links_to_the_deleted_page_for_managers_only(self):
        self.client.force_login(self.manager.user)
        self.assertContains(self.client.get(reverse("content_list")), reverse("content_deleted"))

        self.client.force_login(self.creative.user)
        self.assertNotContains(self.client.get(reverse("content_list")), reverse("content_deleted"))

    def test_a_manager_restores_the_post_and_it_is_live_again(self):
        self.delete_as(self.owner)
        self.client.force_login(self.manager.user)

        response = self.client.post(reverse("content_restore", args=[self.piece_id]))

        self.assertRedirects(response, reverse("content_detail", args=[self.piece_id]), fetch_redirect_response=False)
        row = ContentItem.objects.get(pk=self.piece_id)
        self.assertIsNone(row.deleted_at)
        self.assertIsNone(row.deleted_by_id)
        self.assertTrue(AuditEvent.objects.filter(action="content.restored", entity_id=self.piece_id).exists())

    def test_a_restored_post_does_not_reopen_its_canceled_tasks(self):
        self.delete_as(self.owner)
        self.open_task.refresh_from_db()
        self.assertTrue(self.open_task.is_canceled)
        self.client.force_login(self.owner.user)

        self.client.post(reverse("content_restore", args=[self.piece_id]))

        self.open_task.refresh_from_db()
        self.assertTrue(self.open_task.is_canceled)
        self.assertEqual(self.open_task.cancel_reason, "post_deleted")

    def test_a_creative_cannot_restore_a_post(self):
        self.delete_as(self.owner)
        self.client.force_login(self.creative.user)

        response = self.client.post(reverse("content_restore", args=[self.piece_id]))

        self.assertEqual(response.status_code, 403)
        self.assertFalse(ContentItem.objects.filter(pk=self.piece_id).exists())

    def test_restoring_a_live_post_changes_nothing(self):
        self.client.force_login(self.owner.user)

        response = self.client.post(reverse("content_restore", args=[self.piece_id]))

        self.assertEqual(response.status_code, 404)
        self.assertFalse(AuditEvent.objects.filter(action="content.restored").exists())

    def test_a_manager_cannot_restore_a_post_of_a_client_they_cannot_see(self):
        self.delete_as(self.owner)
        other = Client.objects.create(organization=self.agency, name="Outra")
        ClientAccess.objects.filter(membership=self.manager).delete()
        ClientAccess.objects.create(organization=self.agency, client=other, membership=self.manager)
        self.client.force_login(self.manager.user)

        response = self.client.post(reverse("content_restore", args=[self.piece_id]))

        self.assertEqual(response.status_code, 404)
        self.assertIsNotNone(ContentItem.all_objects.get(pk=self.piece_id).deleted_at)

    def test_the_deleted_page_is_empty_when_nothing_was_deleted(self):
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("content_deleted"))

        self.assertContains(response, "No deleted posts.")
