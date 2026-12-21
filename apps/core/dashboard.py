"""The today-first dashboard (SCR-040, SCR-043, D-65, G-13).

Every figure counts and lists only what the signed-in person can see (client wall, SEC-017). Nothing is
estimated: a figure is a count of rows, and a missing value is shown as N/D by the template.
"""

from datetime import datetime, time, timedelta

from django.db.models import Prefetch, Q
from django.urls import reverse
from django.utils.translation import gettext as _

from apps.accounts.models import Membership, Role
from apps.accounts.profile import is_birthday
from apps.clients.queries import visible_clients
from apps.core.actors import actor_for
from apps.core.timezones import company_today, company_zone
from apps.production.board_settings import column_label
from apps.production.domain.states import ContentState
from apps.production.models import ContentVersion
from apps.production.queries import visible_content
from apps.tasks.queries import visible_tasks


def _day_start(day, zone):
    return datetime.combine(day, time.min, tzinfo=zone)


def _next_month(day):
    return (day.replace(day=28) + timedelta(days=4)).replace(day=1)


def counters(membership, today):
    """The five counters (G-13). Each opens its filtered list; the counts are current, not a period."""
    zone = company_zone(membership.organization)
    content = visible_content(actor_for(membership))
    month_start = _day_start(today.replace(day=1), zone)
    month_end = _day_start(_next_month(today), zone)
    published_or_programmed = content.filter(state__in=[ContentState.SCHEDULED.value, ContentState.PUBLISHED.value])
    this_month = published_or_programmed.filter(
        Q(scheduled_for__gte=month_start, scheduled_for__lt=month_end)
        | Q(published_at__gte=month_start, published_at__lt=month_end)
    ).count()
    content_list = reverse("content_list")
    return [
        {"label": _("Waiting for the client"), "value": content.filter(state=ContentState.CLIENT_REVIEW.value).count(),
         "url": f"{content_list}?state={ContentState.CLIENT_REVIEW.value}"},
        {"label": _("Approved"), "value": content.filter(state=ContentState.APPROVED.value).count(),
         "url": f"{content_list}?state={ContentState.APPROVED.value}"},
        {"label": _("Asked for changes"), "value": content.filter(state=ContentState.CHANGES_REQUESTED.value).count(),
         "url": f"{content_list}?state={ContentState.CHANGES_REQUESTED.value}"},
        {"label": _("Active clients"), "value": visible_clients(membership).count(), "url": reverse("client_list")},
        {"label": _("Scheduled or published this month"), "value": this_month, "url": reverse("content_calendar")},
    ]


def todays_posts(membership, today):
    """Posts whose date is today: the scheduled date, or the planned date while nothing is scheduled."""
    zone = company_zone(membership.organization)
    start = _day_start(today, zone)
    end = _day_start(today + timedelta(days=1), zone)
    newest_first = Prefetch("versions", queryset=ContentVersion.objects.order_by("-number"))
    items = list(
        visible_content(actor_for(membership))
        .filter(
            Q(scheduled_for__gte=start, scheduled_for__lt=end)
            | Q(planned_for__gte=start, planned_for__lt=end, scheduled_for__isnull=True)
        )
        .select_related("client", "column")
        .prefetch_related("networks", newest_first)
        .order_by("planned_for", "scheduled_for", "id")
    )
    for item in items:
        versions = list(item.versions.all())
        item.latest_version = versions[0] if versions else None
        item.display_at = item.scheduled_for or item.planned_for
        item.column_name = column_label(item.column) if item.column else ""
        item.status_label = item.get_state_display()
    return items


def my_tasks(membership, user, today):
    """The signed-in person's open tasks due today, and how many are overdue (SCR-040)."""
    open_tasks = visible_tasks(membership).filter(owner=user, done_at__isnull=True)
    return {
        "today": list(open_tasks.filter(due_date=today).order_by("id")),
        "overdue": open_tasks.filter(due_date__lt=today).count(),
    }


def todays_birthdays(membership, today):
    """Birthdays today: team members, and client people of the clients the person can see (G-24).

    Only the day and the month are compared, so the year is never shown (AUTH rules).
    """
    organization = membership.organization
    team = (
        Membership.objects.filter(organization=organization, birthday_month=today.month)
        .exclude(role=Role.CLIENT)
        .select_related("user")
    )
    client_people = (
        Membership.objects.filter(
            organization=organization,
            role=Role.CLIENT,
            birthday_month=today.month,
            client_accesses__client__in=visible_clients(membership),
        )
        .distinct()
        .select_related("user")
    )
    found = []
    for person, kind in [(m, _("Team")) for m in team] + [(m, _("Client")) for m in client_people]:
        if is_birthday(person, today):
            found.append({"name": person.user.get_full_name() or person.user.username, "kind": kind})
    return found


def build(membership, user):
    today = company_today(membership.organization)
    tasks = my_tasks(membership, user, today)
    return {
        "today": today,
        "user_name": user.first_name or user.username,
        "counters": counters(membership, today),
        "posts": todays_posts(membership, today),
        "tasks_today": tasks["today"],
        "tasks_overdue": tasks["overdue"],
        "tasks_url": reverse("task_list"),
        "birthdays": todays_birthdays(membership, today),
    }

