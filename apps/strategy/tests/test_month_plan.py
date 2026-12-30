"""The assisted 30-day plan (CAL-010, STR-005, AUT-013): a suggestion a person reviews before any post exists."""

import datetime as dt
from unittest import mock

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.exceptions import DomainError, Forbidden
from apps.core.testing import make_membership, make_organization, make_owner
from apps.core.timezones import company_today, company_zone
from apps.notifications.models import Notification
from apps.production.application.content_service import ContentService
from apps.production.domain.states import ContentState
from apps.production.models import ContentItem
from apps.strategy import month_plan
from apps.strategy.models import MonthPlan, SeasonalPick, StrategyVersion

PILLARS = [{"name": "Bastidores", "description": ""}, {"name": "Receitas", "description": ""}]
START = dt.date(2030, 1, 1)


def pick_on(day):
    return SeasonalPick(day=day, name="Dia do Pão")


class SuggestionTests(SimpleTestCase):
    def test_the_days_stay_inside_the_30_days_and_the_pillars_take_turns(self):
        for per_week in range(1, 8):
            with self.subTest(per_week=per_week):
                rows = month_plan.suggested_rows(PILLARS, [], START, per_week)
                days = [row["day"] for row in rows]
                self.assertEqual(days, sorted(set(days)))
                self.assertLessEqual(dt.date.fromisoformat(days[-1]), START + dt.timedelta(days=29))
                self.assertGreaterEqual(len(rows), 30 * per_week // 7)
                self.assertEqual([row["pillar"] for row in rows[:3]], (["Bastidores", "Receitas"] * 2)[:3])

    def test_a_chosen_date_takes_the_place_of_the_nearest_day(self):
        plain = month_plan.suggested_rows(PILLARS, [], START, 2)
        rows = month_plan.suggested_rows(PILLARS, [pick_on(START + dt.timedelta(days=9))], START, 2)

        self.assertEqual(len(rows), len(plain))
        special = [row for row in rows if row["seasonal"]]
        self.assertEqual([(row["day"], row["seasonal"]) for row in special], [("2030-01-10", "Dia do Pão")])

    def test_two_dates_on_the_same_day_and_more_dates_than_posts(self):
        picks = [pick_on(START + dt.timedelta(days=days)) for days in (3, 3, 4, 5, 6, 7)]
        rows = month_plan.suggested_rows(PILLARS, picks, START, 1)
        days = [row["day"] for row in rows]
        self.assertEqual(days, sorted(set(days)))
        for day in ("2030-01-04", "2030-01-05", "2030-01-06", "2030-01-07", "2030-01-08"):
            self.assertIn(day, days)


class MonthPlanTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.creative = make_membership(self.agency, Role.CREATIVE, username="bia")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.creative)
        self.today = company_today(self.agency)

    def strategy(self, state="approved"):
        return StrategyVersion.objects.create(
            organization=self.agency, client=self.bakery, number=StrategyVersion.objects.count() + 1, state=state,
            content={"pillars": PILLARS})

    def suggest(self, **changes):
        given = {"starts_on": self.today, "post_time": dt.time(18, 30), "per_week": "3",
                 "formats": ["instagram:reels", "tiktok:static_that_does_not_exist"],
                 "assignee_pk": self.creative.user_id, **changes}
        return month_plan.create(self.creative, self.bakery, **given)

    @staticmethod
    def typed(plan, **changes):
        given = {"editorial": "1", "capacity": "1"}
        for number, row in enumerate(plan.rows):
            given.update({f"day{number}": row["day"], f"title{number}": row["title"], f"keep{number}": "1"})
        return {key: value for key, value in {**given, **changes}.items() if value is not None}

    # CAL-010, STR-005
    def test_it_needs_a_strategy_the_client_approved(self):
        for state in ("draft", "sent", "returned"):
            self.strategy(state)
        with self.assertRaises(DomainError):
            self.suggest()

    # CAL-010: nothing exists before a person approves
    def test_the_suggestion_creates_no_post_and_the_approval_creates_drafts_only(self):
        self.strategy()
        plan = self.suggest()
        self.assertFalse(ContentItem.objects.exists())
        self.assertEqual(plan.network_formats, {"instagram": ["reels"]})

        month_plan.approve(self.owner, self.bakery, plan.pk, self.typed(plan, title0="Fornada das 6h", keep1=None))

        posts = ContentItem.objects.order_by("planned_for")
        self.assertEqual(posts.count(), len(plan.rows) - 1)
        self.assertEqual({post.state for post in posts}, {ContentState.DRAFT.value})
        self.assertEqual(posts[0].title, "Fornada das 6h")
        self.assertEqual(posts[0].planned_for.astimezone(company_zone(self.agency)).time(), dt.time(18, 30))
        plan.refresh_from_db()
        self.assertEqual((plan.state, plan.approved_by, plan.posts_created),
                         ("approved", self.owner.user, posts.count()))
        # One message for the plan, not one per post.
        self.assertEqual([n.kind for n in Notification.objects.filter(recipient=self.creative.user)], ["plan_assigned"])

    # CAL-010: "editorial and capacity review before use"
    def test_both_reviews_are_needed_and_only_who_approves_can_give_them(self):
        self.strategy()
        plan = self.suggest()
        for missing in ("editorial", "capacity"):
            with self.subTest(missing=missing), self.assertRaises(DomainError):
                month_plan.approve(self.owner, self.bakery, plan.pk, self.typed(plan, **{missing: None}))
        with self.assertRaises(Forbidden):
            month_plan.approve(self.creative, self.bakery, plan.pk, self.typed(plan))
        self.assertFalse(ContentItem.objects.exists())

    def test_all_the_posts_or_none(self):
        self.strategy()
        plan, real, calls = self.suggest(), ContentService.create, []

        def fail_on_the_third(service, *args, **kwargs):
            calls.append(1)
            if len(calls) == 3:
                raise DomainError("No.")
            return real(service, *args, **kwargs)

        with mock.patch.object(ContentService, "create", fail_on_the_third), self.assertRaises(DomainError):
            month_plan.approve(self.owner, self.bakery, plan.pk, self.typed(plan))

        self.assertFalse(ContentItem.objects.exists())
        plan.refresh_from_db()
        self.assertEqual(plan.state, "draft")

    def test_it_is_approved_once(self):
        self.strategy()
        plan = self.suggest()
        month_plan.approve(self.owner, self.bakery, plan.pk, self.typed(plan))
        count = ContentItem.objects.count()
        with self.assertRaises(DomainError):
            month_plan.approve(self.owner, self.bakery, plan.pk, self.typed(plan))
        self.assertEqual(ContentItem.objects.count(), count)

    def test_wrong_answers_are_refused(self):
        self.strategy()
        for change in ({"starts_on": self.today - dt.timedelta(days=1)}, {"starts_on": None}, {"post_time": None},
                       {"per_week": "8"}, {"per_week": "0"}, {"per_week": "x"}, {"formats": ["instagram:nada"]},
                       {"assignee_pk": make_owner(make_organization("Outra")).user_id}):
            with self.subTest(change=change), self.assertRaises(DomainError):
                self.suggest(**change)
        plan = self.suggest()
        far = (plan.starts_on + dt.timedelta(days=30)).isoformat()
        for change in ({"day0": far}, {"day0": "amanhã"}, {"title0": " "}):
            with self.subTest(change=change), self.assertRaises(DomainError):
                month_plan.save(self.creative, self.bakery, plan.pk, self.typed(plan, **change))

    def test_the_load_is_counted_from_the_records(self):
        self.strategy()
        first = self.suggest()
        month_plan.approve(self.owner, self.bakery, first.pk, self.typed(first))
        second = self.suggest()
        self.assertEqual(month_plan.load_of(second),
                         {"posts": len(first.rows), "tasks": 0, "new": len(second.rows)})

    def test_a_new_suggestion_discards_the_draft_and_the_page_does_the_whole_path(self):
        self.strategy()
        self.suggest()
        self.client.force_login(self.owner.user)
        page = reverse("client_month_plan", args=[self.bakery.pk])
        self.client.post(page, {"action": "discard", "plan": month_plan.current(self.bakery).pk})
        response = self.client.post(page, {
            "action": "create", "starts_on": self.today.isoformat(), "post_time": "10:00", "per_week": "2",
            "formats": ["instagram:reels"], "assignee": self.creative.user_id})
        self.assertRedirects(response, page)
        plan = month_plan.current(self.bakery)

        kept = self.client.post(page, {"action": "approve", "plan": plan.pk, **self.typed(plan, title0="Meu título",
                                                                                     capacity=None)})
        self.assertContains(kept, "Meu título", status_code=400)
        self.client.post(page, {"action": "approve", "plan": plan.pk, **self.typed(plan)})
        self.assertEqual(ContentItem.objects.count(), len(plan.rows))
        self.assertEqual(MonthPlan.objects.filter(state="discarded").count(), 1)
