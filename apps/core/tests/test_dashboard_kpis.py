"""Dashboard figures (SCR-040, D-37 answer 8b and 8d). No invented numbers.

- Productivity is the share of pieces published with a planned date that were published
  on that planned day. With nothing to measure it is "no data", not 0 or a guess.
- "My day" lists only the signed-in person's open tasks that are due today or overdue.
"""

from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.clients.models import Client
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.domain.content import ContentFormat
from apps.production.domain.states import ContentState
from apps.production.models import ContentItem
from apps.tasks.models import Task


class DashboardKpiTests(TestCase):
    def setUp(self):
        self.organization = make_organization("Agência KPI")
        self.owner = make_owner(self.organization)
        self.client_record = Client.objects.create(organization=self.organization, name="Cliente KPI")
        self.client.force_login(self.owner.user)
        self.url = reverse("home")

    def published_piece(self, planned_for, published_at):
        return ContentItem.objects.create(
            organization=self.organization,
            client=self.client_record,
            title="Post",
            content_format=ContentFormat.FEED.value,
            state=ContentState.PUBLISHED.value,
            planned_for=planned_for,
            published_at=published_at,
        )

    def test_productivity_is_no_data_without_planned_publications(self):
        response = self.client.get(self.url)
        self.assertIsNone(response.context["kpis"]["productivity"])
        self.assertContains(response, "No data")

    def test_productivity_counts_only_pieces_published_on_their_planned_day(self):
        now = timezone.now()
        self.published_piece(planned_for=now, published_at=now)  # on time
        self.published_piece(planned_for=now - timedelta(days=2), published_at=now)  # late
        response = self.client.get(self.url)
        self.assertEqual(response.context["kpis"]["productivity"], 50)

    def test_active_clients_counts_the_visible_clients(self):
        response = self.client.get(self.url)
        self.assertEqual(response.context["kpis"]["active_clients"], 1)

    def test_my_day_shows_only_my_open_tasks_due_today_or_overdue(self):
        other = make_membership(self.organization, Role.ACCOUNT_MANAGER, username="outra-pessoa")
        today = timezone.localdate()
        Task.objects.create(organization=self.organization, title="Minha tarefa", owner=self.owner.user, due_date=today)
        Task.objects.create(organization=self.organization, title="Tarefa alheia", owner=other.user, due_date=today)
        Task.objects.create(
            organization=self.organization, title="Futura", owner=self.owner.user, due_date=today + timedelta(days=3)
        )
        response = self.client.get(self.url)
        self.assertEqual([task.title for task in response.context["my_day"]], ["Minha tarefa"])
