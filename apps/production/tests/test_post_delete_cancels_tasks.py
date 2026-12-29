"""Deleting a post (DAT-007; Igor, 2026-12-23): its open tasks are canceled, and the reason keeps what we knew.

Done tasks stay done. A scheduled or published post is refused until it is unscheduled or unpublished. A deleted
post is hidden from every screen. A canceled task cannot be ticked, is shown as canceled on the calendar, and
is not counted as open on the dashboard. Answer 13A (2026-12-28): the delete is a soft delete that owners and
managers can restore; those tests are in test_post_soft_delete_restore.py.
"""

import datetime as dt

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.clients.models import Client
from apps.core.actors import actor_for
from apps.core.exceptions import DomainError
from apps.core.testing import make_organization, make_owner
from apps.production.composition import build_content_service
from apps.production.domain.content import Content, ContentFormat, Network, VersionData
from apps.production.domain.states import ContentState
from apps.production.models import ContentItem
from apps.production.tests.post_data import PLANNED_FOR
from apps.tasks.models import Task

DUE = dt.date(2030, 5, 10)


class DeletePostTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.piece_id = build_content_service().create(
            actor_for(self.owner),
            client_id=self.bakery.pk,
            networks=["instagram", "facebook"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title="Bolo de cenoura",
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Legenda", media_url=""),
        )
        self.open_task = Task.objects.create(
            organization=self.agency, client=self.bakery, title="Responder comentários",
            owner=self.owner.user, due_date=DUE, content_id=self.piece_id,
        )
        self.done_task = Task.objects.create(
            organization=self.agency, client=self.bakery, title="Foto do bolo",
            owner=self.owner.user, due_date=DUE, content_id=self.piece_id, done_at=timezone.now(),
        )
        self.client.force_login(self.owner.user)

    def delete(self):
        return self.client.post(reverse("content_delete", args=[self.piece_id]))

    def test_deleting_a_post_hides_it_and_keeps_the_record(self):
        self.delete()

        self.assertFalse(ContentItem.objects.filter(pk=self.piece_id).exists())
        self.assertTrue(ContentItem.all_objects.filter(pk=self.piece_id, deleted_at__isnull=False).exists())

    def test_the_open_task_is_canceled_with_a_reason_and_the_facts(self):
        self.delete()

        self.open_task.refresh_from_db()
        self.assertTrue(self.open_task.is_canceled)
        self.assertEqual(self.open_task.cancel_reason, "post_deleted")
        self.assertEqual(self.open_task.cancel_details["post_title"], "Bolo de cenoura")
        self.assertEqual(self.open_task.cancel_details["client_name"], "Padaria")
        self.assertCountEqual(self.open_task.cancel_details["networks"], ["instagram", "facebook"])
        self.assertEqual(self.open_task.cancel_details["deleted_by_user_id"], str(self.owner.user_id))
        self.assertEqual(self.open_task.cancel_details["versions"], 1)

    def test_a_done_task_stays_done(self):
        self.delete()

        self.done_task.refresh_from_db()
        self.assertTrue(self.done_task.is_done)
        self.assertFalse(self.done_task.is_canceled)

    def test_the_canceled_task_page_shows_why_it_was_canceled(self):
        self.delete()

        response = self.client.get(reverse("task_edit", args=[self.open_task.pk]))

        self.assertContains(response, "This task is canceled")
        self.assertContains(response, "Bolo de cenoura")
        self.assertContains(response, "Padaria")

    def test_a_canceled_task_cannot_be_ticked(self):
        self.delete()

        response = self.client.post(reverse("task_toggle", args=[self.open_task.pk]))

        self.open_task.refresh_from_db()
        self.assertIsNone(self.open_task.done_at)
        self.assertEqual(response.status_code, 302)

    def test_a_canceled_task_is_not_counted_as_open_on_the_dashboard(self):
        self.delete()

        response = self.client.get(reverse("home"))

        self.assertNotContains(response, "Responder comentários")

    def test_the_post_page_does_not_open_after_delete(self):
        self.delete()

        self.assertEqual(self.client.get(reverse("content_detail", args=[self.piece_id])).status_code, 404)

    def test_the_delete_button_asks_first(self):
        response = self.client.get(reverse("content_detail", args=[self.piece_id]))

        self.assertContains(response, 'action="' + reverse("content_delete", args=[self.piece_id]) + '"')
        self.assertContains(response, "Its open tasks will be canceled")


class DeleteRuleTests(SimpleTestCase):
    def piece(self, state):
        return Content(
            organization_id=1, client_id=1, title="Post", networks=[Network.INSTAGRAM],
            content_format=ContentFormat.FEED, client_approval_required=True, state=state,
        )

    def test_a_draft_can_be_deleted(self):
        self.piece(ContentState.DRAFT).check_deletable()

    def test_a_scheduled_post_is_refused_until_unscheduled(self):
        with self.assertRaisesMessage(DomainError, "A scheduled post cannot be deleted. Unschedule it first."):
            self.piece(ContentState.SCHEDULED).check_deletable()

    def test_a_published_post_is_refused_until_the_publication_is_undone(self):
        with self.assertRaisesMessage(DomainError, "A published post cannot be deleted. Undo the publication first."):
            self.piece(ContentState.PUBLISHED).check_deletable()


class DeleteNeedsTaskPermissionTests(TestCase):
    """Igor, 2026-12-23 (answer 1A): deleting cancels the open tasks, so the actor must be able to change each one.

    Under the current rules a task on a post has that post's client (TaskForm refuses any other), so the check
    matters for a freelancer, who may change only the tasks given to them or written by them (D-188, D-190).
    """

    def setUp(self):
        from apps.accounts.roles import Role
        from apps.clients.models import ClientAccess
        from apps.core.testing import make_membership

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
            assignee_ids=[self.owner.user_id, self.creative.user_id, self.manager.user_id, self.freelancer.user_id],
            planned_for=PLANNED_FOR,
            title="Bolo de cenoura",
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Legenda", media_url=""),
        )

    def agency_task(self):
        return Task.objects.create(
            organization=self.agency, client=None, title="Tarefa da agência",
            owner=self.owner.user, due_date=DUE, content_id=self.piece_id,
        )

    def test_a_freelancer_cannot_delete_a_post_with_an_open_task_of_somebody_else(self):
        task = self.agency_task()

        with self.assertRaises(DomainError):
            build_content_service().delete(actor_for(self.freelancer), self.piece_id)
        self.assertTrue(ContentItem.objects.filter(pk=self.piece_id).exists())

        Task.objects.filter(pk=task.pk).update(owner=self.freelancer.user)
        build_content_service().delete(actor_for(self.freelancer), self.piece_id)
        self.assertFalse(ContentItem.objects.filter(pk=self.piece_id).exists())

    def test_a_creative_can_delete_it_because_agency_tasks_are_the_whole_teams(self):
        self.agency_task()

        build_content_service().delete(actor_for(self.creative), self.piece_id)

        self.assertFalse(ContentItem.objects.filter(pk=self.piece_id).exists())

    def test_the_account_manager_can_delete_it_because_they_can_change_agency_tasks(self):
        self.agency_task()

        build_content_service().delete(actor_for(self.manager), self.piece_id)

        self.assertFalse(ContentItem.objects.filter(pk=self.piece_id).exists())

    def test_a_creative_can_delete_a_post_whose_open_tasks_are_all_of_their_client(self):
        Task.objects.create(
            organization=self.agency, client=self.bakery, title="Foto", owner=self.owner.user,
            due_date=DUE, content_id=self.piece_id,
        )

        build_content_service().delete(actor_for(self.creative), self.piece_id)

        self.assertFalse(ContentItem.objects.filter(pk=self.piece_id).exists())

    def test_a_refused_delete_cancels_no_task(self):
        task = self.agency_task()

        with self.assertRaises(DomainError):
            build_content_service().delete(actor_for(self.freelancer), self.piece_id)

        task.refresh_from_db()
        self.assertIsNone(task.canceled_at)
