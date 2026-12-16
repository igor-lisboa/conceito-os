"""Daily jobs run from the first GET of the day (DLV-080, NTF-007): once per day, safe on failure."""

import datetime
from unittest import mock

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.core.daily import run_once_per_day
from apps.core.models import ScheduledRun
from apps.core.testing import make_membership, make_organization, make_owner
from apps.notifications.models import Notification
from apps.tasks.models import Task

TODAY = datetime.date(2026, 12, 16)


class RunOncePerDayTests(TestCase):
    def test_runs_once_per_day(self):
        action = mock.Mock()
        self.assertTrue(run_once_per_day("job", action, day=TODAY))
        self.assertFalse(run_once_per_day("job", action, day=TODAY))
        action.assert_called_once()

    def test_runs_again_on_the_next_day(self):
        action = mock.Mock()
        run_once_per_day("job", action, day=TODAY)
        run_once_per_day("job", action, day=TODAY + datetime.timedelta(days=1))
        self.assertEqual(action.call_count, 2)
        self.assertEqual(ScheduledRun.objects.get(name="job").last_run_on, TODAY + datetime.timedelta(days=1))

    def test_a_failing_job_is_logged_not_raised_and_not_retried_today(self):
        action = mock.Mock(side_effect=RuntimeError("boom"))
        with self.assertLogs("apps.core.daily", level="ERROR"):
            self.assertTrue(run_once_per_day("job", action, day=TODAY))
        self.assertFalse(run_once_per_day("job", action, day=TODAY))
        action.assert_called_once()


class DailyJobsMiddlewareTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER)
        Task.objects.create(
            organization=self.agency, title="Enviar relatório", owner=self.manager.user,
            due_date=timezone.localdate() + datetime.timedelta(days=1),
        )

    def test_first_page_load_of_the_day_sends_the_reminder_once(self):
        self.client.force_login(self.owner.user)
        self.client.get(reverse("home"))
        self.client.get(reverse("home"))
        self.assertEqual(Notification.objects.filter(kind="task_due_soon").count(), 1)

    def test_a_post_does_not_run_the_jobs(self):
        self.client.force_login(self.owner.user)
        self.client.post(reverse("task_create"), {"title": "x", "client": "", "owner": "", "due_date": ""})
        self.assertFalse(ScheduledRun.objects.filter(name="due_reminders").exists())
