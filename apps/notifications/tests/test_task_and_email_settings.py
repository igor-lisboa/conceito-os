"""Task assigned and task due soon (NTF-007), and the per-person inbox and email choices (NTF-005, PROPOSAL)."""

import datetime

from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.testing import make_membership, make_organization, make_owner
from apps.notifications.adapters import DjangoNotifier
from apps.notifications.models import Notification, NotificationPreference
from apps.tasks.models import Task
from apps.tasks.notify import send_due_reminders


class TaskAssignedTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="ana")
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.clinic = Client.objects.create(organization=self.agency, name="Clínica")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.manager)
        self.client.force_login(self.owner.user)

    def create_task(self, **data):
        # A date is required (CAL-021).
        payload = {"title": "Revisar legenda", "client": "", "owner": "", "due_date": "2030-12-01"}
        payload.update(data)
        return self.client.post(reverse("task_create"), payload)

    def test_the_person_assigned_is_told_by_inbox_and_email(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.create_task(owner=self.manager.user.pk, client=self.bakery.pk)

        notification = Notification.objects.get(recipient=self.manager.user, kind="task_assigned")
        self.assertIn("Revisar legenda", notification.message)
        self.assertEqual(notification.url, reverse("task_list") + "?mine=1")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.manager.user.email])

    def test_the_person_who_assigns_is_not_told(self):
        self.create_task(owner=self.owner.user.pk)

        self.assertFalse(Notification.objects.filter(kind="task_assigned").exists())

    def test_a_task_without_a_person_notifies_nobody(self):
        self.create_task(owner="")

        self.assertFalse(Notification.objects.filter(kind="task_assigned").exists())

    def test_nobody_is_told_about_a_client_they_cannot_see(self):
        self.create_task(owner=self.manager.user.pk, client=self.clinic.pk)

        self.assertFalse(Notification.objects.filter(kind="task_assigned").exists())
        self.assertEqual(Task.objects.count(), 1)  # the task itself is still saved


class TaskDueSoonTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER)
        self.today = timezone.localdate()

    def task(self, due_in, owner=None, done=False, title="Enviar relatório"):
        task = Task.objects.create(
            organization=self.agency, title=title, owner=owner or self.manager.user,
            due_date=self.today + datetime.timedelta(days=due_in),
        )
        if done:
            task.mark_done()
        return task

    # CAL-029
    def test_a_task_due_within_the_default_three_days_reminds_its_owner(self):
        self.task(due_in=3)

        self.assertEqual(send_due_reminders(self.today), 1)
        notification = Notification.objects.get(recipient=self.manager.user, kind="task_due_soon")
        self.assertIn("Enviar relatório", notification.message)

    def test_a_task_due_later_than_the_window_is_not_reminded(self):
        self.task(due_in=4)

        self.assertEqual(send_due_reminders(self.today), 0)

    def test_a_done_task_is_not_reminded(self):
        self.task(due_in=1, done=True)

        self.assertEqual(send_due_reminders(self.today), 0)

    def test_running_it_twice_sends_one_reminder(self):
        self.task(due_in=2)

        send_due_reminders(self.today)
        send_due_reminders(self.today)

        self.assertEqual(Notification.objects.filter(kind="task_due_soon").count(), 1)

    def test_each_company_uses_its_own_number_of_days(self):
        self.agency.task_reminder_days = 1
        self.agency.save(update_fields=["task_reminder_days"])

        self.task(due_in=2)
        self.assertEqual(send_due_reminders(self.today), 0)

    def test_the_command_runs_the_same_reminders(self):
        self.task(due_in=0)

        call_command("send_due_reminders")

        self.assertEqual(Notification.objects.filter(kind="task_due_soon").count(), 1)

    def test_the_company_sets_the_days_on_its_settings_page(self):
        self.client.force_login(self.owner.user)
        response = self.client.post(reverse("organization_settings"), {
            "name": self.agency.name, "timezone": "America/Sao_Paulo", "task_reminder_days": "5",
            "currencies": ["BRL"],
        })

        self.assertEqual(response.status_code, 302)
        self.agency.refresh_from_db()
        self.assertEqual(self.agency.task_reminder_days, 5)

    def test_the_company_sets_its_contact_email_and_a_wrong_one_is_refused(self):  # AUTH-014, POR-031
        self.client.force_login(self.owner.user)
        data = {"name": self.agency.name, "timezone": "America/Sao_Paulo", "task_reminder_days": "3",
                "currencies": ["BRL"]}

        self.client.post(reverse("organization_settings"), {**data, "contact_email": "ola@agencia.example.com"})
        refused = self.client.post(reverse("organization_settings"), {**data, "contact_email": "not-an-email"})

        self.assertEqual(refused.status_code, 200)
        self.agency.refresh_from_db()
        self.assertEqual(self.agency.contact_email, "ola@agencia.example.com")

    def test_the_days_must_be_between_one_and_thirty(self):
        self.client.force_login(self.owner.user)
        response = self.client.post(reverse("organization_settings"), {
            "name": self.agency.name, "timezone": "America/Sao_Paulo", "task_reminder_days": "0",
        })

        self.assertEqual(response.status_code, 200)


class NotificationChoicesTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client_user = make_membership(self.agency, Role.CLIENT)
        self.client.force_login(self.owner.user)

    def notify_mention(self):
        with self.captureOnCommitCallbacks(execute=True):
            DjangoNotifier().notify_users(
                users=[self.owner.user], kind="mention", organization_id=self.agency.pk,
                title="Post", actor_user_id=None, event_key="mention:x", url="/content/1/",
                extra={"author": "Ana"},
            )

    def test_the_settings_page_lists_internal_kinds_for_internal_people(self):
        response = self.client.get(reverse("notification_settings"))

        self.assertContains(response, 'name="inbox_task_assigned"')
        self.assertContains(response, 'name="email_mention"')
        self.assertNotContains(response, 'name="email_client_review"')

    def test_the_settings_page_lists_client_kinds_for_client_people(self):
        self.client.force_login(self.client_user.user)
        response = self.client.get(reverse("notification_settings"))

        self.assertContains(response, 'name="email_client_review"')
        self.assertNotContains(response, 'name="email_task_assigned"')

    def test_turning_the_email_off_keeps_the_inbox_notification(self):
        self.client.post(reverse("notification_settings"), {"inbox_mention": "on"})

        self.notify_mention()

        self.assertTrue(Notification.objects.filter(recipient=self.owner.user, kind="mention").exists())
        self.assertEqual(mail.outbox, [])

    def test_turning_the_inbox_off_hides_it_but_still_sends_the_email(self):
        self.client.post(reverse("notification_settings"), {"email_mention": "on"})

        self.notify_mention()

        self.assertEqual(Notification.objects.filter(recipient=self.owner.user, kind="mention").count(), 1)
        self.assertEqual(len(mail.outbox), 1)
        inbox = self.client.get(reverse("notification_list"))
        self.assertNotContains(inbox, "mentioned you")

    def test_turning_both_off_still_writes_the_notification_once(self):
        self.client.post(reverse("notification_settings"), {})

        self.notify_mention()
        self.notify_mention()

        self.assertEqual(Notification.objects.filter(recipient=self.owner.user, kind="mention").count(), 1)
        self.assertEqual(mail.outbox, [])

    def test_the_unread_badge_does_not_count_hidden_kinds(self):
        NotificationPreference.objects.create(user=self.owner.user, kind="mention", inbox_enabled=False)
        self.notify_mention()

        response = self.client.get(reverse("notification_list"))

        self.assertEqual(response.context["unread_notification_count"], 0)
