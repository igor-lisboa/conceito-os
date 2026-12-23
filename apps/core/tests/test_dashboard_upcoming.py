"""Home lists the work due in the next days (CAL-036, DLV-218, UXC-61).

Tomorrow and the days after it, up to UPCOMING_DAYS ahead (Claude's call, one week). Only what the person can
see: their own open tasks and the posts of the clients they can see.
"""

import datetime as dt

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.dashboard import UPCOMING_DAYS
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.domain.content import ContentFormat
from apps.production.domain.states import ContentState
from apps.production.models import ContentItem
from apps.tasks.models import Task


class UpcomingWorkTests(TestCase):
    def setUp(self):
        self.organization = make_organization("Agência Próximos")
        self.organization.timezone = "America/Sao_Paulo"
        self.organization.save(update_fields=["timezone"])
        self.owner = make_owner(self.organization)
        self.padaria = Client.objects.create(organization=self.organization, name="Padaria")
        self.loja = Client.objects.create(organization=self.organization, name="Loja")
        self.today = timezone.localdate()
        self.client.force_login(self.owner.user)
        self.url = reverse("home")

    def day(self, offset):
        return self.today + dt.timedelta(days=offset)

    def at_noon(self, day):
        return dt.datetime(day.year, day.month, day.day, 12, 0, tzinfo=timezone.get_current_timezone())

    def post_on(self, client, offset, title):
        return ContentItem.objects.create(
            organization=self.organization, client=client, title=title,
            content_format=ContentFormat.FEED.value, state=ContentState.DRAFT.value,
            scheduled_for=self.at_noon(self.day(offset)),
        )

    def upcoming_titles(self, response):
        return {item.title for day in response.context["upcoming"] for item in day["posts"]}

    def test_tomorrow_is_listed_and_today_is_not(self):
        self.post_on(self.padaria, 0, "Hoje")
        self.post_on(self.padaria, 1, "Amanhã")

        response = self.client.get(self.url)

        self.assertEqual(self.upcoming_titles(response), {"Amanhã"})

    def test_the_window_ends_at_the_last_upcoming_day(self):
        self.post_on(self.padaria, UPCOMING_DAYS, "Último dia")
        self.post_on(self.padaria, UPCOMING_DAYS + 1, "Depois")

        response = self.client.get(self.url)

        self.assertEqual(self.upcoming_titles(response), {"Último dia"})

    def test_each_day_with_work_is_its_own_group_in_date_order(self):
        self.post_on(self.padaria, 3, "Terceiro")
        self.post_on(self.padaria, 1, "Primeiro")

        days = [group["day"] for group in self.client.get(self.url).context["upcoming"]]

        self.assertEqual(days, [self.day(1), self.day(3)])

    def test_my_open_tasks_in_the_window_are_listed_by_day(self):
        Task.objects.create(organization=self.organization, title="Minha amanhã", owner=self.owner.user,
                            due_date=self.day(1))
        Task.objects.create(organization=self.organization, title="Minha feita", owner=self.owner.user,
                            due_date=self.day(2), done_at=timezone.now())
        other = make_membership(self.organization, Role.ACCOUNT_MANAGER, username="outra-proxima")
        Task.objects.create(organization=self.organization, title="Alheia", owner=other.user, due_date=self.day(1))

        response = self.client.get(self.url)

        tasks = [task.title for group in response.context["upcoming"] for task in group["tasks"]]
        self.assertEqual(tasks, ["Minha amanhã"])
        self.assertContains(response, "Task: Minha amanhã")

    def test_a_person_does_not_see_posts_of_a_client_they_cannot_see(self):
        self.post_on(self.loja, 1, "Da loja")
        manager = make_membership(self.organization, Role.ACCOUNT_MANAGER, username="gerente-proxima")
        ClientAccess.objects.create(organization=self.organization, client=self.padaria, membership=manager)
        self.post_on(self.padaria, 1, "Da padaria")
        self.client.force_login(manager.user)

        response = self.client.get(self.url)

        self.assertEqual(self.upcoming_titles(response), {"Da padaria"})

    def test_nothing_in_the_window_says_so(self):
        self.post_on(self.padaria, UPCOMING_DAYS + 5, "Longe")

        response = self.client.get(self.url)

        self.assertEqual(response.context["upcoming"], [])
        self.assertContains(response, f"Nothing planned or due in the next {UPCOMING_DAYS} days")
        self.assertContains(response, "Coming up")
