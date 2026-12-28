"""The home lists of today are paged, so a busy day shows every post and task (Igor, 2026-12-28)."""

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.core.testing import make_organization, make_owner
from apps.tasks.models import Task


class TodayListsPagingTests(TestCase):
    def setUp(self):
        self.organization = make_organization("Agência Muitas Tarefas")
        self.owner = make_owner(self.organization)
        self.client.force_login(self.owner.user)
        today = timezone.localdate()
        for number in range(22):  # 22 tasks due today: two pages of 20 and 2
            Task.objects.create(
                organization=self.organization, title=f"Tarefa {number:02d}", owner=self.owner.user, due_date=today,
            )

    def test_today_tasks_are_paged_and_the_rest_is_reachable(self):
        first = self.client.get(reverse("home"))
        second = self.client.get(reverse("home"), {"tasks_page": 2})

        self.assertEqual(len(first.context["tasks_today"]), 20)
        self.assertEqual(len(second.context["tasks_today"]), 2)
        self.assertContains(second, "Page 2 of 2")
