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
from apps.production.stage_look import stage_class
from apps.tasks.queries import visible_tasks


def _of_client(queryset, client):
    return queryset.filter(client=client) if client else queryset


def _day_start(day, zone):
    return datetime.combine(day, time.min, tzinfo=zone)


def _next_month(day):
    return (day.replace(day=28) + timedelta(days=4)).replace(day=1)


def counters(membership, today, client=None):
    """The five counters (G-13). Each opens its filtered list; the counts are current, not a period.
    With one client chosen (D-173) they count that client, and "Active clients" says nothing, so it is left out."""
    zone = company_zone(membership.organization)
    content = _of_client(visible_content(actor_for(membership)), client)
    month_start = _day_start(today.replace(day=1), zone)
    month_end = _day_start(_next_month(today), zone)
    published_or_programmed = content.filter(state__in=[ContentState.SCHEDULED.value, ContentState.PUBLISHED.value])
    this_month = published_or_programmed.filter(
        Q(scheduled_for__gte=month_start, scheduled_for__lt=month_end)
        | Q(published_at__gte=month_start, published_at__lt=month_end)
    ).count()
    content_list = reverse("content_list")
    chosen = f"&client={client.pk}" if client else ""
    figures = [
        {"label": _("Waiting for the client"),
         "value": content.filter(state=ContentState.CLIENT_REVIEW.value).count(),
         "stage": stage_class(ContentState.CLIENT_REVIEW),
         "url": f"{content_list}?state={ContentState.CLIENT_REVIEW.value}{chosen}"},
        {"label": _("Approved"),
         "value": content.filter(state=ContentState.APPROVED.value).count(),
         "stage": stage_class(ContentState.APPROVED),
         "url": f"{content_list}?state={ContentState.APPROVED.value}{chosen}"},
        {"label": _("Asked for changes"),
         "value": content.filter(state=ContentState.CHANGES_REQUESTED.value).count(),
         "stage": stage_class(ContentState.CHANGES_REQUESTED),
         "url": f"{content_list}?state={ContentState.CHANGES_REQUESTED.value}{chosen}"},
        {"label": _("Active clients"), "value": visible_clients(membership).count(), "url": reverse("client_list")},
        {"label": _("Scheduled or published this month"), "value": this_month,
         "url": reverse("content_calendar") + (f"?client={client.pk}" if client else "")},
    ]
    return [figure for figure in figures if client is None or figure["url"] != reverse("client_list")]


# How many days after today the home lists (DLV-218, CAL-036). The spec says "at least tomorrow" and leaves
# the number open; Claude's call: one week. Change it here only.
UPCOMING_DAYS = 7


def _posts_between(membership, first_day, last_day, client=None):
    """Posts dated from first_day to last_day (both included, company days): the scheduled date, or the
    planned date while nothing is scheduled."""
    zone = company_zone(membership.organization)
    start = _day_start(first_day, zone)
    end = _day_start(last_day + timedelta(days=1), zone)
    newest_first = Prefetch("versions", queryset=ContentVersion.objects.order_by("-number"))
    items = list(
        _of_client(visible_content(actor_for(membership)), client)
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


def todays_posts(membership, today, client=None):
    """Posts whose date is today: the scheduled date, or the planned date while nothing is scheduled."""
    return _posts_between(membership, today, today, client)


def upcoming(membership, user, today, client=None):
    """Work due in the next days (CAL-036, DLV-218): posts the person can see and their open tasks,
    grouped by day from tomorrow on. Days with nothing are left out."""
    zone = company_zone(membership.organization)
    first = today + timedelta(days=1)
    last = today + timedelta(days=UPCOMING_DAYS)
    posts_by_day, tasks_by_day = {}, {}
    for item in _posts_between(membership, first, last, client):
        posts_by_day.setdefault(item.display_at.astimezone(zone).date(), []).append(item)
    open_tasks = _of_client(visible_tasks(membership), client).filter(
        owner=user, done_at__isnull=True, canceled_at__isnull=True
    )
    for task in open_tasks.filter(due_date__gte=first, due_date__lte=last).order_by("due_date", "id"):
        tasks_by_day.setdefault(task.due_date, []).append(task)
    days = []
    for offset in range(1, UPCOMING_DAYS + 1):
        day = today + timedelta(days=offset)
        if day in posts_by_day or day in tasks_by_day:
            days.append({"day": day, "posts": posts_by_day.get(day, []), "tasks": tasks_by_day.get(day, [])})
    return days


def my_tasks(membership, user, today, client=None):
    """The signed-in person's open tasks due today, and how many are overdue (SCR-040)."""
    open_tasks = _of_client(visible_tasks(membership), client).filter(
        owner=user, done_at__isnull=True, canceled_at__isnull=True
    )
    return {
        "today": list(open_tasks.filter(due_date=today).order_by("id")),
        "overdue": open_tasks.filter(due_date__lt=today).count(),
    }


def todays_birthdays(membership, today, client=None):
    """Birthdays today: team members, and client people of the clients the person can see (G-24).

    Only the day and the month are compared, so the year is never shown (AUTH rules).
    """
    organization = membership.organization
    clients = [client] if client else visible_clients(membership)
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
            client_accesses__client__in=clients,
        )
        .distinct()
        .select_related("user")
    )
    found = []
    for person, kind in [(m, _("Team")) for m in team] + [(m, _("Client")) for m in client_people]:
        if is_birthday(person, today):
            found.append({"name": person.user.get_full_name() or person.user.username, "kind": kind})
    return found


def build(membership, user, client=None):
    """Everything the home page shows, for one client when it is given."""
    today = company_today(membership.organization)
    tasks = my_tasks(membership, user, today, client)
    return {
        "today": today,
        "user_name": user.first_name or user.username,
        "counters": counters(membership, today, client),
        "posts": todays_posts(membership, today, client),
        "tasks_today": tasks["today"],
        "tasks_overdue": tasks["overdue"],
        "tasks_url": reverse("task_list") + (f"?client={client.pk}" if client else ""),
        "upcoming": upcoming(membership, user, today, client),
        "upcoming_days": UPCOMING_DAYS,
        "birthdays": todays_birthdays(membership, today, client),
        "only_client": client,
    }

