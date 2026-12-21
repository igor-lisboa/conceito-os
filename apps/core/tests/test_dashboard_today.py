"""The today-first dashboard (SCR-040, SCR-043, D-65, G-13, DLV-053).

Counts and lists only what the person can see. Figures are counts of rows, never estimates. The old blocks
(productivity, clients that need attention, performance, Mia) are gone; productivity returns with DLV-212.
"""

import datetime as dt

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Membership
from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.domain.content import ContentFormat
from apps.production.domain.states import ContentState
from apps.production.models import ContentItem, ContentVersion
from apps.tasks.models import Task


class TodayDashboardTests(TestCase):
    def setUp(self):
        self.organization = make_organization("Agência Hoje")
        self.organization.timezone = "America/Sao_Paulo"
        self.organization.save(update_fields=["timezone"])
        self.owner = make_owner(self.organization)
        self.padaria = Client.objects.create(organization=self.organization, name="Padaria")
        self.loja = Client.objects.create(organization=self.organization, name="Loja")
        self.today = timezone.localdate()
        self.client.force_login(self.owner.user)
        self.url = reverse("home")

    def piece(self, client, when=None, state=ContentState.DRAFT.value, field="scheduled_for", **extra):
        item = ContentItem.objects.create(
            organization=self.organization, client=client, title=extra.pop("title", "Post"),
            content_format=ContentFormat.FEED.value, state=state,
            **({field: when} if when else {}), **extra,
        )
        return item

    def at_noon(self, day):
        return dt.datetime(day.year, day.month, day.day, 12, 0, tzinfo=timezone.get_current_timezone())

    # Counters (G-13)

    def test_counters_count_the_current_states(self):
        self.piece(self.padaria, state=ContentState.CLIENT_REVIEW.value, title="Esperando")
        self.piece(self.padaria, state=ContentState.APPROVED.value, title="Aprovado")
        self.piece(self.loja, state=ContentState.CHANGES_REQUESTED.value, title="Ajuste")

        counters = {c["label"]: c["value"] for c in self.client.get(self.url).context["counters"]}

        self.assertEqual(counters["Waiting for the client"], 1)
        self.assertEqual(counters["Approved"], 1)
        self.assertEqual(counters["Asked for changes"], 1)
        self.assertEqual(counters["Active clients"], 2)

    def test_scheduled_or_published_this_month_ignores_other_months_and_drafts(self):
        self.piece(self.padaria, self.at_noon(self.today), state=ContentState.SCHEDULED.value)
        self.piece(self.padaria, self.at_noon(self.today), state=ContentState.DRAFT.value)
        last_month = self.today.replace(day=1) - dt.timedelta(days=3)
        self.piece(self.padaria, self.at_noon(last_month), state=ContentState.SCHEDULED.value)

        counters = {c["label"]: c["value"] for c in self.client.get(self.url).context["counters"]}

        self.assertEqual(counters["Scheduled or published this month"], 1)

    def test_a_counter_links_to_its_filtered_list(self):
        counters = self.client.get(self.url).context["counters"]

        self.assertIn(f"state={ContentState.CLIENT_REVIEW.value}", counters[0]["url"])

    # Today's posts

    def test_todays_posts_show_the_scheduled_and_the_planned_ones_of_today_only(self):
        self.piece(self.padaria, self.at_noon(self.today), state=ContentState.SCHEDULED.value, title="Agendado hoje")
        self.piece(
            self.loja, self.at_noon(self.today), field="planned_for", state=ContentState.PLANNED.value,
            title="Planejado hoje",
        )
        self.piece(self.padaria, self.at_noon(self.today - dt.timedelta(days=1)),
                   state=ContentState.SCHEDULED.value, title="Ontem")

        titles = {item.title for item in self.client.get(self.url).context["posts"]}

        self.assertEqual(titles, {"Agendado hoje", "Planejado hoje"})

    def test_a_today_post_has_a_read_only_preview_with_the_latest_caption(self):
        item = self.piece(
            self.padaria, self.at_noon(self.today), state=ContentState.SCHEDULED.value, title="Com legenda",
        )
        ContentVersion.objects.create(organization=self.organization, content=item, number=1, caption="Legenda final")

        response = self.client.get(self.url)

        self.assertContains(response, "Legenda final")
        self.assertContains(response, "N/D")  # no media link on this version

    def test_no_post_today_says_so(self):
        self.assertContains(self.client.get(self.url), "No post planned for today.")

    def test_an_account_manager_does_not_see_posts_of_a_client_they_cannot_see(self):
        manager = make_membership(self.organization, Role.ACCOUNT_MANAGER, username="gerente-hoje")
        ClientAccess.objects.create(organization=self.organization, client=self.padaria, membership=manager)
        self.piece(self.loja, self.at_noon(self.today), state=ContentState.SCHEDULED.value, title="Da loja")
        self.client.force_login(manager.user)

        response = self.client.get(self.url)

        self.assertNotContains(response, "Da loja")
        self.assertEqual(response.context["counters"][3]["value"], 1)

    def test_the_day_is_the_company_day_not_utc(self):
        # 02:30 UTC on the next day is still today in São Paulo (UTC-3).
        late = dt.datetime(self.today.year, self.today.month, self.today.day, 23, 30, tzinfo=dt.UTC)
        self.piece(self.padaria, late, state=ContentState.SCHEDULED.value, title="Noite")

        titles = {item.title for item in self.client.get(self.url).context["posts"]}

        self.assertIn("Noite", titles)

    # My tasks today

    def test_my_tasks_today_are_mine_open_and_due_today(self):
        other = make_membership(self.organization, Role.ACCOUNT_MANAGER, username="outra-hoje")
        Task.objects.create(organization=self.organization, title="Minha", owner=self.owner.user, due_date=self.today)
        Task.objects.create(organization=self.organization, title="Alheia", owner=other.user, due_date=self.today)
        Task.objects.create(organization=self.organization, title="Feita", owner=self.owner.user,
                            due_date=self.today, done_at=timezone.now())

        response = self.client.get(self.url)

        self.assertEqual([t.title for t in response.context["tasks_today"]], ["Minha"])

    def test_the_overdue_count_is_shown_and_links_to_the_tasks(self):
        Task.objects.create(organization=self.organization, title="Atrasada", owner=self.owner.user,
                            due_date=self.today - dt.timedelta(days=2))

        response = self.client.get(self.url)

        self.assertEqual(response.context["tasks_overdue"], 1)
        self.assertContains(response, "Overdue: 1")
        self.assertContains(response, reverse("task_list"))

    def test_no_task_today_says_so(self):
        self.assertContains(self.client.get(self.url), "No tasks due today.")

    # Birthdays today (G-24)

    def set_birthday(self, membership, day):
        Membership.objects.filter(pk=membership.pk).update(birthday_day=day.day, birthday_month=day.month)

    def test_a_team_birthday_today_is_listed(self):
        ana = make_membership(self.organization, Role.CREATIVE, username="ana-aniversario")
        self.set_birthday(ana, self.today)

        response = self.client.get(self.url)

        self.assertContains(response, "Birthdays today")
        self.assertEqual(response.context["birthdays"][0]["kind"], "Team")

    def test_a_birthday_on_another_day_is_not_listed_and_the_block_is_hidden(self):
        ana = make_membership(self.organization, Role.CREATIVE, username="ana-outro-dia")
        self.set_birthday(ana, self.today + dt.timedelta(days=3))

        response = self.client.get(self.url)

        self.assertEqual(response.context["birthdays"], [])
        self.assertNotContains(response, "Birthdays today")

    def test_a_client_persons_birthday_shows_only_to_someone_who_sees_that_client(self):
        person = make_membership(self.organization, Role.CLIENT, username="cliente-aniversario")
        ClientAccess.objects.create(organization=self.organization, client=self.padaria, membership=person)
        self.set_birthday(person, self.today)
        manager = make_membership(self.organization, Role.ACCOUNT_MANAGER, username="gerente-aniversario")

        self.assertEqual(len(self.client.get(self.url).context["birthdays"]), 1)
        self.client.force_login(manager.user)
        self.assertEqual(self.client.get(self.url).context["birthdays"], [])

    # Old blocks are gone (DLV-053)

    def test_the_old_blocks_are_not_on_the_dashboard(self):
        response = self.client.get(self.url)

        for old in ("Clients that need attention", "Content performance", "Mia Insights", "Productivity"):
            self.assertNotContains(response, old)

    def test_a_client_person_still_goes_to_the_portal(self):
        person = make_membership(self.organization, Role.CLIENT, username="cliente-portal")
        self.client.force_login(person.user)

        self.assertRedirects(self.client.get(self.url), reverse("portal_list"))
