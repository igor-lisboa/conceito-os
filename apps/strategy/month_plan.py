"""The assisted 30-day plan (CAL-010, STR-005, AUT-013; D-207).

An approved strategy and the dates chosen for the client give a list of suggested days. No text is invented: a row
has a day, a pillar and a working title. A person changes the rows, looks at the team's load, and approves; only then
the posts exist, all as drafts, which go through the same review as any other post.
"""

import datetime as dt

from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date

from apps.accounts.permissions import Capability
from apps.core.actors import actor_for
from apps.core.exceptions import DomainError, NotFound
from apps.core.timezones import company_today, company_zone
from apps.notifications.adapters import DjangoNotifier
from apps.production.composition import build_content_service
from apps.production.domain.content import ALLOWED_FORMATS, Network, VersionData
from apps.production.domain.states import ContentState
from apps.production.forms import team_people
from apps.production.models import ContentItem
from apps.tasks.models import Task

from .access import audit, require_client
from .documents import STRATEGY
from .models import MonthPlan, PlanState, SeasonalPick
from .versions import approved

DAYS = 30
FINISHED = (ContentState.PUBLISHED.value,)


def clean_formats(values):
    """["instagram:reels"] -> {"instagram": ["reels"]}, only what the network accepts."""
    chosen = {}
    for network in Network:
        formats = [item.value for item in ALLOWED_FORMATS[network] if f"{network.value}:{item.value}" in values]
        if formats:
            chosen[network.value] = formats
    return chosen


def suggested_rows(pillars, picks, starts_on, per_week):
    """The days of the plan. The pillars take turns; a chosen date takes the post of the nearest suggested day."""
    days = [starts_on + dt.timedelta(days=week * 7 + number * 7 // per_week)
            for week in range(DAYS // 7 + 1) for number in range(per_week)]
    last = starts_on + dt.timedelta(days=DAYS - 1)
    days = [day for day in days if day <= last]
    special = {}
    for pick in picks:
        free = [day for day in days if day not in special]
        nearest = min(free, key=lambda day: abs((day - pick.day).days), default=None)
        if nearest is not None and abs((nearest - pick.day).days) < 7:
            days.remove(nearest)
        if pick.day not in days:
            days.append(pick.day)
        special[pick.day] = str(pick.label)
    rows = []
    for number, day in enumerate(sorted(days)):
        pillar = pillars[number % len(pillars)]["name"]
        subject = special.get(day) or f"{day:%d/%m}"
        rows.append({"day": day.isoformat(), "title": f"{pillar} · {subject}"[:200], "pillar": pillar,
                     "seasonal": special.get(day, ""), "keep": True})
    return rows


@transaction.atomic
def create(membership, client, *, starts_on, post_time, per_week, formats, assignee_pk):
    require_client(membership, client)
    strategy = approved(client, STRATEGY)
    if strategy is None:
        raise DomainError("The 30-day plan needs a strategy the client approved.")
    if starts_on is None or starts_on < company_today(client.organization):
        raise DomainError("Choose a first day from today on.")
    if post_time is None:
        raise DomainError("Choose the time of the posts.")
    if not str(per_week).isdecimal() or not 1 <= int(per_week) <= 7:
        raise DomainError("Choose from 1 to 7 posts a week.")
    network_formats = clean_formats(formats)
    if not network_formats:
        raise DomainError("Choose at least one format.")
    assignee = team_people(client.organization).filter(pk=assignee_pk).first() if assignee_pk else None
    if assignee is None:
        raise DomainError("Choose who takes care of the posts.")
    picks = SeasonalPick.objects.filter(
        client=client, day__gte=starts_on, day__lt=starts_on + dt.timedelta(days=DAYS))
    MonthPlan.objects.filter(client=client, state=PlanState.DRAFT).update(state=PlanState.DISCARDED)
    plan = MonthPlan.objects.create(
        organization=client.organization, client=client, strategy=strategy, starts_on=starts_on, post_time=post_time,
        posts_per_week=int(per_week), network_formats=network_formats, assignee=assignee, created_by=membership.user,
        rows=suggested_rows(strategy.content["pillars"], picks, starts_on, int(per_week)))
    audit(membership, "month_plan.created", plan, rows=len(plan.rows))
    return plan


def current(client):
    """The draft being reviewed, if there is one."""
    return MonthPlan.objects.filter(client=client, state=PlanState.DRAFT).select_related("assignee").first()


def _draft(client, pk):
    plan = MonthPlan.objects.select_for_update().filter(client=client, pk=pk).first()
    if plan is None:
        raise NotFound("Plan not found.")
    if plan.state != PlanState.DRAFT:
        raise DomainError("This plan is no longer a draft.")
    return plan


def _clean_rows(plan, given):
    first, last = plan.starts_on, plan.starts_on + dt.timedelta(days=DAYS - 1)
    rows = []
    for number, row in enumerate(plan.rows):
        try:
            day = parse_date(given.get(f"day{number}") or "")
        except ValueError:
            day = None
        title, keep = (given.get(f"title{number}") or "").strip(), bool(given.get(f"keep{number}"))
        if keep and (day is None or not first <= day <= last):
            raise DomainError("Each day must be inside the 30 days of the plan.")
        if keep and not title:
            raise DomainError("Each post needs a title.")
        if len(title) > 200:
            raise DomainError("The text is too long.")
        rows.append({**row, "day": day.isoformat() if day else row["day"], "title": title or row["title"],
                     "keep": keep})
    return rows


@transaction.atomic
def save(membership, client, pk, given):
    require_client(membership, client)
    plan = _draft(client, pk)
    plan.rows = _clean_rows(plan, given)
    plan.save(update_fields=["rows"])
    return plan


@transaction.atomic
def discard(membership, client, pk):
    require_client(membership, client)
    plan = _draft(client, pk)
    plan.state = PlanState.DISCARDED
    plan.save(update_fields=["state"])
    audit(membership, "month_plan.discarded", plan)


def load_of(plan):
    """What the person already has in those 30 days, counted from the records (the capacity review of CAL-010)."""
    last = plan.starts_on + dt.timedelta(days=DAYS - 1)
    zone = company_zone(plan.organization)
    start = dt.datetime.combine(plan.starts_on, dt.time.min, tzinfo=zone)
    return {
        "posts": ContentItem.objects.filter(
            organization=plan.organization, assignees=plan.assignee, planned_for__gte=start,
            planned_for__lt=start + dt.timedelta(days=DAYS)).exclude(state__in=FINISHED).count(),
        "tasks": Task.objects.filter(
            organization=plan.organization, owner=plan.assignee, due_date__range=(plan.starts_on, last),
            done_at__isnull=True, canceled_at__isnull=True).count(),
        "new": sum(row["keep"] for row in plan.rows),
    }


@transaction.atomic
def approve(membership, client, pk, given):
    """The person confirms the texts and the load, and the posts are created as drafts: all of them or none."""
    require_client(membership, client, Capability.APPROVE_INTERNAL)
    plan = _draft(client, pk)
    if not (given.get("editorial") and given.get("capacity")):
        raise DomainError("Confirm that you reviewed the posts and the team's load.")
    plan.rows = _clean_rows(plan, given)
    kept = [row for row in plan.rows if row["keep"]]
    if not kept:
        raise DomainError("Keep at least one post.")
    if plan.assignee_id is None:
        raise DomainError("Choose who takes care of the posts.")
    today, zone = company_today(client.organization), company_zone(client.organization)
    if any(dt.date.fromisoformat(row["day"]) < today for row in kept):
        raise DomainError("One of the days has passed. Change it before you approve the plan.")
    service, actor = build_content_service(), actor_for(membership)
    service.notifier = None  # one message for the whole plan, below, instead of one per post
    for row in kept:
        service.create(
            actor, client_id=client.pk, title=row["title"], networks=list(plan.network_formats),
            network_formats=plan.network_formats, assignee_ids=[plan.assignee_id],
            planned_for=dt.datetime.combine(dt.date.fromisoformat(row["day"]), plan.post_time, tzinfo=zone),
            version=VersionData(),
        )
    plan.state, plan.approved_by, plan.approved_at = PlanState.APPROVED, membership.user, timezone.now()
    plan.posts_created = len(kept)
    plan.save()
    audit(membership, "month_plan.approved", plan, posts=len(kept))
    DjangoNotifier().notify_users(
        users=[plan.assignee], kind="plan_assigned", organization_id=client.organization_id, title=client.name,
        actor_user_id=membership.user_id, event_key=f"plan_assigned:{plan.pk}", extra={"count": len(kept)},
        url=f"{reverse('content_calendar')}?client={client.pk}&month={plan.starts_on:%Y-%m}")
    return plan
