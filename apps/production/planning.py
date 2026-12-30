"""Calendar, production board and duplicating a piece (TD-04, TD-05, CAL-004).

Views for planning the work. They reuse visible_content, so what a person sees here
is the same as in the rest of the app.
"""

import calendar
import datetime as dt
import json
from collections import defaultdict
from types import SimpleNamespace
from urllib.parse import urlencode

from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import TemplateView

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.models import Membership
from apps.accounts.permissions import Capability, has_capability
from apps.accounts.roles import Role
from apps.clients.campaigns import selectable_campaigns
from apps.clients.focus import AGENCY as AGENCY_TASKS
from apps.clients.queries import visible_clients
from apps.core.actors import actor_for
from apps.core.choices import translated_choices
from apps.core.http import run_action
from apps.core.pagination import LIST_PAGE_SIZE, paged
from apps.core.timezones import company_today, company_zone
from apps.tasks.queries import visible_tasks

from .approval_progress import add_card_facts
from .board import approver_choices_by_client, drop_targets
from .board_settings import active_columns, column_label
from .composition import build_content_service
from .domain.board import ColumnKind
from .domain.content import Network, VersionData
from .domain.states import ContentState
from .forms import team_people, with_client_approval
from .models import ContentVersion
from .post_views import seen_counts
from .queries import accounts_still_in_use, visible_content
from .stage_look import CONTENT_STATUS_ICONS


def _month_start(text):
    try:
        year, month = (int(part) for part in text.split("-"))
        return dt.date(year, month, 1)
    except (ValueError, AttributeError):
        return None


def _shift_month(day, months):
    index = day.year * 12 + (day.month - 1) + months
    return dt.date(index // 12, index % 12 + 1, 1)


def _set_content_status(item):
    state = ContentState(item.state)
    item.status_icon, item.status_key = CONTENT_STATUS_ICONS[state]
    item.status_label = gettext(state.label)
    return item


def calendar_legend():
    """What each calendar icon and colour means, in the person's language: pieces and tasks (CAL-031, D-133)."""
    labels = dict(translated_choices(ContentState))
    pieces = [
        {"icon": icon, "key": key, "label": labels[state.value]}
        for state, (icon, key) in CONTENT_STATUS_ICONS.items()
    ]
    tasks = [
        {"icon": "☐", "key": "task-open", "label": gettext("Task open")},
        {"icon": "✓", "key": "task-done", "label": gettext("Task done")},
        {"icon": "!", "key": "task-overdue", "label": gettext("Task overdue")},
        {"icon": "×", "key": "task-canceled", "label": gettext("Task canceled")},
    ]
    return pieces + tasks


class PlanningFilterForm(forms.Form):
    """Filters for the calendar and the board (CAL-001). The URL keeps them; an empty field is no filter."""

    client = forms.ModelChoiceField(label=_("Client"), queryset=None, required=False, empty_label=_("All clients"))
    network = forms.ChoiceField(label=_("Network"), choices=[], required=False)
    # Posts filter by assignee; tasks, which have one owner, filter by the same person (CAL-021).
    assignee = forms.ModelChoiceField(label=_("Assignee"), queryset=None, required=False, empty_label=_("Everyone"))
    # UXC-15, D-131: the agenda can show the tasks of one lead (CRM people only; others do not get the filter).
    lead = forms.ModelChoiceField(label=_("Lead"), queryset=None, required=False, empty_label=_("All"))
    state = forms.ChoiceField(label=_("State"), choices=[], required=False)
    campaign = forms.ModelChoiceField(label=_("Campaign"), queryset=None, required=False, empty_label=_("All"))
    # The board filters by the month of the post date (PRO-033, DLV-036); the calendar has its own month.
    month = forms.CharField(
        label=_("Month"), required=False, max_length=7, widget=forms.TextInput(attrs={"type": "month"})
    )

    def __init__(self, *args, membership, show_state=False, show_month=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["client"].queryset = visible_clients(membership)
        self.fields["campaign"].queryset = selectable_campaigns(membership)
        if has_capability(membership, Capability.MANAGE_CRM):
            from apps.crm.models import Lead

            self.fields["lead"].queryset = Lead.objects.filter(organization=membership.organization)
        else:
            del self.fields["lead"]
        self.fields["network"].choices = [("", _("All"))] + translated_choices(Network)
        # Assignees are people of this organization only (tenant isolation).
        self.fields["assignee"].queryset = team_people(membership.organization)
        if show_state:
            self.fields["state"].choices = [("", _("All"))] + translated_choices(ContentState)
        else:
            del self.fields["state"]
        if not show_month:
            del self.fields["month"]
        self.company_zone = company_zone(membership.organization)

    @property
    def active(self):
        """True when any filter is set, so the filter panel opens (NAV-014)."""
        return any(self.data.get(name) for name in self.fields)

    @property
    def more_active(self):
        """True when a filter other than the client is set: the calendar keeps those under "More filters"."""
        return any(self.data.get(name) for name in self.fields if name != "client")

    def clean_month(self):
        text = self.cleaned_data.get("month", "")
        if not text:
            return None
        month = _month_start(text)
        if month is None:
            raise forms.ValidationError(_("Enter a month as YYYY-MM."))
        return month

    def apply(self, queryset):
        if not self.is_valid():
            return queryset
        values = self.cleaned_data
        if values.get("month"):
            month = values["month"]
            start = dt.datetime.combine(month, dt.time.min, tzinfo=self.company_zone)
            end = dt.datetime.combine(_shift_month(month, 1), dt.time.min, tzinfo=self.company_zone)
            queryset = queryset.filter(planned_for__gte=start, planned_for__lt=end)
        if values.get("client"):
            queryset = queryset.filter(client=values["client"])
        if values.get("network"):
            queryset = queryset.filter(networks__network=values["network"])
        if values.get("assignee"):
            queryset = queryset.filter(assignees=values["assignee"])
        if values.get("state"):
            queryset = queryset.filter(state=values["state"])
        if values.get("campaign"):
            queryset = queryset.filter(campaign=values["campaign"])
        return queryset


CHIPS_PER_DAY = 3  # PROPOSAL: posts a month cell shows before "+N more" (CAL-014).
CALENDAR_VIEWS = ("month", "people", "week", "five", "four")
FIVE_DAY_RADIUS = 2  # two days before today, today and two days after (CAL-018).
FIVE_DAY_STEP = 5  # PROPOSAL: previous and next move the five-day window by five days (CAL-018).
FOUR_DAY_SPAN = 3  # four days: the anchor day and the three days after it (CAL-032, D-133).


def _anchor_day(text):
    try:
        return dt.date.fromisoformat(text)
    except (ValueError, TypeError):
        return None


def _day_range(view, month, anchor):
    """First and last day shown, inclusive. The week runs Sunday to Saturday (CAL-017)."""
    if view == "week":
        first = anchor - dt.timedelta(days=(anchor.weekday() + 1) % 7)
        return first, first + dt.timedelta(days=6)
    if view == "five":
        return anchor - dt.timedelta(days=FIVE_DAY_RADIUS), anchor + dt.timedelta(days=FIVE_DAY_RADIUS)
    if view == "four":
        return anchor, anchor + dt.timedelta(days=FOUR_DAY_SPAN)
    return month, _shift_month(month, 1) - dt.timedelta(days=1)


def _calendar_url(query, **changes):
    """The current URL with some parameters changed. Filters stay in the URL (CAL-019)."""
    updated = query.copy()
    updated.pop("month", None)
    updated.pop("date", None)
    for name, value in changes.items():
        updated[name] = value
    return "?" + updated.urlencode()


def _place(item, when, zone, *, is_planned, can_move, by_day):
    """Put a piece on its day. The day is the company's; the template shows the time in the viewer's zone (D-89)."""
    local = when.astimezone(zone)
    item.display_at = when
    item.url = reverse("content_detail", args=[item.pk])
    item.is_task = False
    item.sort_time = local.time()
    item.is_planned = is_planned
    item.can_move = can_move
    versions = list(item.versions.all())
    item.latest_version = versions[0] if versions else None
    item.column_name = column_label(item.column) if item.column else ""
    _set_content_status(item)
    by_day[local.date()].append(item)


def _calendar_entries(membership, filters, first, last):
    """Pieces by day for the days from first to last, inclusive (CAL-011, D-89).

    Day boundaries are the company's time zone, so "a day" is the organization's day.
    Posts load only for a chosen client (CAL-045, D-172): never for all clients together.
    """
    if not _chosen_client(filters):
        return defaultdict(list)
    zone = company_zone(membership.organization)
    actor = actor_for(membership)
    start = dt.datetime.combine(first, dt.time.min, tzinfo=zone)
    end = dt.datetime.combine(last + dt.timedelta(days=1), dt.time.min, tzinfo=zone)
    scheduled = visible_content(actor).filter(scheduled_for__gte=start, scheduled_for__lt=end)
    # Planned pieces without a schedule yet (PRO-015). Published pieces keep their schedule, so they are excluded.
    planned = visible_content(actor).filter(planned_for__gte=start, planned_for__lt=end, scheduled_for__isnull=True)
    scheduled = filters.apply(scheduled)
    planned = with_client_approval(filters.apply(planned))
    # Newest version first, so the day preview shows the latest caption and media link.
    newest_first = Prefetch("versions", queryset=ContentVersion.objects.order_by("-number"))
    by_day = defaultdict(list)
    shown_with_it = ("networks", "client__network_handles", newest_first)
    for item in scheduled.select_related("client", "column").prefetch_related(*shown_with_it):
        _place(item, item.scheduled_for, zone, is_planned=False, can_move=False, by_day=by_day)
    for item in planned.select_related("client", "column").prefetch_related(*shown_with_it):
        # A move that would remove a client approval goes through the piece page, where it is confirmed.
        can_move = item.state not in (ContentState.SCHEDULED, ContentState.PUBLISHED) and not item.client_approved
        _place(item, item.planned_for, zone, is_planned=True, can_move=can_move, by_day=by_day)
    for day_items in by_day.values():
        day_items.sort(key=lambda item: item.sort_time)
    return by_day


def _task_chip(task, today):
    """One task as the calendar shows it: its status (canceled, done, overdue or open), its edit link and the
    fields its preview shows (Igor, 2026-12-28: tasks on the calendar can be checked without opening them)."""
    if task.canceled_at:
        key, icon, label = "task-canceled", "×", _("Task canceled")
    elif task.done_at:
        key, icon, label = "task-done", "✓", _("Task done")
    elif task.due_date < today:
        key, icon, label = "task-overdue", "!", _("Task overdue")
    else:
        key, icon, label = "task-open", "☐", _("Task open")
    return SimpleNamespace(
        pk=task.pk, title=task.title, client=task.client, url=reverse("task_edit", args=[task.pk]),
        display_at=None, sort_time=dt.time.max, is_planned=False, can_move=False, is_task=True,
        status_key=key, status_icon=icon, status_label=gettext(label), latest_version=None,
        tag_key=task.tag or "none", tag_label=task.get_tag_display() if task.tag else "",
        can_toggle=key in ("task-open", "task-overdue"),
        owner_name=(task.owner.get_full_name() or task.owner.username) if task.owner else "",
        due_date=task.due_date, deadline=task.deadline, notes=task.notes,
    )


def _people_rows(membership, filters, today, first, last):
    """The people × days view (CAL-024, Igor 2026-12-23): one row per team member, one column per day.

    Each cell lists that person's tasks due that day. The row of "no person" collects tasks with nobody on them.
    Tasks load only once a client is chosen (UXC-39); the person filter then applies.
    """
    scope = _task_scope(filters)
    if scope is None:
        return []
    cleaned = filters.cleaned_data if filters.is_bound and filters.is_valid() else {}
    tasks = visible_tasks(membership).filter(due_date__gte=first, due_date__lte=last).select_related("client", "owner")
    tasks = tasks.filter(**scope)
    members = get_user_model().objects.filter(
        memberships__in=Membership.objects.filter(organization=membership.organization).exclude(role=Role.CLIENT.value)
    ).distinct().order_by("username")
    if cleaned.get("assignee"):
        tasks = tasks.filter(owner=cleaned["assignee"])
        members = members.filter(pk=cleaned["assignee"].pk)
    days = [first + dt.timedelta(days=index) for index in range((last - first).days + 1)]
    chips = defaultdict(list)
    for task in tasks:
        chips[(task.owner_id, task.due_date)].append(_task_chip(task, today))

    def row(name, owner_id):
        return {
            "name": name,
            "cells": [{"date": day, "items": chips.get((owner_id, day), []), "is_today": day == today} for day in days],
        }

    rows = [row(member.get_full_name() or member.username, member.pk) for member in members]
    if any(owner_id is None for owner_id, _day in chips):
        rows.append(row(gettext("No person"), None))
    return rows


def _chosen_client(filters):
    """The client the calendar is open on, or None: not chosen, or not one this person can see."""
    return filters.cleaned_data.get("client") if filters.is_bound and filters.is_valid() else None


def _task_scope(filters):
    """Which tasks the calendar shows: one client's, the agency's own (no client), or None (UXC-39).

    Tasks load only once a client is chosen, or the agency's own tasks are asked for.
    """
    if getattr(filters, "agency_tasks", False):
        return {"client__isnull": True}
    cleaned = filters.cleaned_data if filters.is_bound and filters.is_valid() else {}
    if cleaned.get("lead"):
        return {"lead": cleaned["lead"]}
    client = cleaned.get("client")
    return {"client": client} if client else None


def _task_entries(membership, filters, today, first, last, by_day):
    """Tasks due on each day from first to last, added to the same days as the pieces (CAL-031, CAL-035, D-133).

    A task shows its status: open, done, overdue or canceled (its post was deleted). It links to its edit page.
    Tasks load only after a client is chosen (UXC-39); the person filter then applies.
    """
    scope = _task_scope(filters)
    if scope is None:
        return by_day
    cleaned = filters.cleaned_data if filters.is_bound and filters.is_valid() else {}
    tasks = visible_tasks(membership).filter(due_date__gte=first, due_date__lte=last).select_related("client", "owner")
    tasks = tasks.filter(**scope)
    if cleaned.get("assignee"):
        tasks = tasks.filter(owner=cleaned["assignee"])
    for task in tasks:
        by_day[task.due_date].append(_task_chip(task, today))
    for day_items in by_day.values():
        day_items.sort(key=lambda item: item.sort_time)
    return by_day


def _undated_tasks(membership, filters):
    """Tasks with no date (D-133, Igor 2026-12-23): the merged Agenda lists them under the calendar.

    Like the dated tasks, they load only once a client is chosen (UXC-39).
    """
    scope = _task_scope(filters)
    if scope is None:
        return []
    cleaned = filters.cleaned_data if filters.is_bound and filters.is_valid() else {}
    tasks = visible_tasks(membership).filter(due_date__isnull=True).select_related("client", "owner")
    tasks = tasks.filter(**scope)
    if cleaned.get("assignee"):
        tasks = tasks.filter(owner=cleaned["assignee"])
    return list(tasks)


def _seasonal_dates(filters, first, last):
    """The dates a person chose for the client on this period (CAL-046). They are not posts or tasks."""
    from apps.strategy.models import SeasonalPick

    client = _chosen_client(filters)
    return SeasonalPick.objects.filter(client=client, day__range=(first, last)) if client else []


def _cell(day, items, today, in_month=True, limit=CHIPS_PER_DAY):
    return {
        "date": day,
        "items": items,
        "shown": items if limit is None else items[:limit],
        "more": 0 if limit is None else max(0, len(items) - limit),
        "in_month": in_month,
        "is_today": day == today,
    }


class ContentCalendarView(CapabilityRequiredMixin, TemplateView):
    """One client's posts and tasks by day (CAL-045, D-172): month, people, week, five-day and four-day views.

    Nothing loads before a client (or the agency's own tasks) is chosen. On phones the month grid shows how many
    items each day has and a tap opens the day; the day views are a list.
    """

    required_capability = Capability.ACCESS_INTERNAL
    template_name = "production/calendar.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = self.request.membership
        query = self.request.GET.copy()
        # Client first: with exactly one client visible, that client is the filter (D-133). It stays in the URL.
        if "client" not in query:
            clients = list(visible_clients(membership)[:2])
            if len(clients) == 1:
                query["client"] = str(clients[0].pk)
        view = query.get("view") if query.get("view") in CALENDAR_VIEWS else "month"
        # The agency's own tasks (no client) are a choice of the client filter; the form only knows clients.
        agency_tasks = query.get("client") == AGENCY_TASKS
        form_data = query.copy()
        if agency_tasks:
            form_data.pop("client")
        filters = PlanningFilterForm(form_data or None, membership=membership)
        filters.agency_tasks = agency_tasks
        today = company_today(membership.organization)
        requested_month = _month_start(query.get("month", ""))
        month = requested_month or today.replace(day=1)
        anchor = _anchor_day(query.get("date", "")) or (requested_month or today)
        first, last = _day_range(view, month, anchor)
        by_day = _calendar_entries(membership, filters, first, last)
        by_day = _task_entries(membership, filters, today, first, last, by_day)

        if view in ("month", "people"):
            previous = {"view": view, "month": _shift_month(month, -1).strftime("%Y-%m")}
            following = {"view": view, "month": _shift_month(month, 1).strftime("%Y-%m")}
            today_target = {"view": view, "month": today.strftime("%Y-%m")}
            hidden = [("view", view), ("month", month.strftime("%Y-%m"))]
        else:
            step = dt.timedelta(days={"week": 7, "five": FIVE_DAY_STEP, "four": FOUR_DAY_SPAN + 1}[view])
            previous = {"view": view, "date": (anchor - step).isoformat()}
            following = {"view": view, "date": (anchor + step).isoformat()}
            today_target = {"view": view, "date": today.isoformat()}
            hidden = [("view", view), ("date", anchor.isoformat())]

        def switch(target):
            if target in ("month", "people"):
                same_month = view in ("month", "people")
                return {"view": target, "month": (month if same_month else anchor).strftime("%Y-%m")}
            return {"view": target, "date": anchor.isoformat()}

        view_options = [
            {"key": key, "label": label, "url": _calendar_url(query, **switch(key)), "current": key == view}
            for key, label in (
                ("month", _("Month")), ("people", _("People")), ("week", _("Week")),
                ("five", _("Five days")), ("four", _("Four days")),
            )
        ]
        weeks = [
            [_cell(day, by_day.get(day, []), today, in_month=day.month == month.month) for day in week]
            for week in calendar.Calendar(firstweekday=0).monthdatescalendar(month.year, month.month)
        ]
        # Week and five-day views list every piece of the day; only the month grid collapses them.
        days = [
            _cell(first + dt.timedelta(days=index), by_day.get(first + dt.timedelta(days=index), []), today, limit=None)
            for index in range((last - first).days + 1)
        ]
        context.update(
            {
                "filters": filters,
                "view": view,
                "view_options": view_options,
                "month": month,
                "first": first,
                "last": last,
                "today": today,
                "hidden_params": hidden,
                "clear_url": "?" + urlencode([*hidden, ("client", query.get("client", ""))]),
                "previous_url": _calendar_url(query, **previous),
                "next_url": _calendar_url(query, **following),
                "today_url": _calendar_url(query, **today_target),
                "legend_content": calendar_legend(),
                "weeks": weeks,
                "days": days,
                "people_rows": _people_rows(membership, filters, today, first, last) if view == "people" else [],
                "dialog_days": [cell for week in weeks for cell in week if cell["items"]] if view == "month" else [],
                "agenda": [(day, by_day[day]) for day in sorted(by_day) if by_day[day]],
                "weekday_names": [gettext(name) for name in _weekday_names()],
                "undated_tasks": _undated_tasks(membership, filters),
                "seasonal_dates": _seasonal_dates(filters, first, last),
                "needs_client": _task_scope(filters) is None,
                "chosen_client": _chosen_client(filters),
                "client_options": visible_clients(membership).order_by("name"),
                "agency_tasks": filters.agency_tasks,
                "agency_value": AGENCY_TASKS,
                "month_is_empty": not any(cell["items"] for week in weeks for cell in week if cell["in_month"]),
                "can_create_post": has_capability(membership, Capability.CREATE_CONTENT),
                "can_create_task": has_capability(membership, Capability.EDIT_CONTENT),
                # The Deleted pages are for owners and managers (D-137).
                "can_see_deleted": has_capability(membership, Capability.APPROVE_INTERNAL),
            }
        )
        return context


def _weekday_names():
    return ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


# States that mean the client approved the current version (the approval is kept after publication failed, PRO-041).
APPROVED_LIKE_STATES = {ContentState.APPROVED.value, ContentState.SCHEDULED.value, ContentState.FAILED.value,
                        ContentState.PUBLISHED.value}


# Columns whose cards are grouped in month folders by their date (PRO-032).
FOLDED_BY_MONTH = {ColumnKind.SCHEDULED: "scheduled_for", ColumnKind.PUBLISHED: "published_at"}


def _month_folders(items, kind, organization, today):
    """Group a Programado or Publicado column by month of its scheduled or publication date (PRO-032).

    Returns None for every other column. The current month and later months open; older months close
    (Claude's call G-67, PRO-032 says only "older months are closed"). A card with no date goes to a
    folder with month None, shown as N/D, and stays open.
    """
    field = FOLDED_BY_MONTH.get(kind)
    if field is None:
        return None
    zone = company_zone(organization)
    buckets = defaultdict(list)
    for item in items:
        moment = getattr(item, field)
        key = moment.astimezone(zone).date().replace(day=1) if moment else None
        buckets[key].append(item)
    current = today.replace(day=1)
    dated = sorted(key for key in buckets if key is not None)
    keys = dated + ([None] if None in buckets else [])
    return [
        {"month": key, "items": buckets[key], "open": key is None or key >= current}
        for key in keys
    ]


class ContentBoardView(CapabilityRequiredMixin, TemplateView):
    """The production board: one column per board column (DLV-034), cards in each. Cards drag between columns."""

    required_capability = Capability.ACCESS_INTERNAL
    template_name = "production/board.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = self.request.membership
        actor = actor_for(membership)
        context["can_create"] = has_capability(membership, Capability.CREATE_CONTENT)
        context["can_edit_columns"] = has_capability(membership, Capability.EDIT_BOARD_COLUMNS)
        filters = PlanningFilterForm(self.request.GET or None, membership=membership, show_month=True)
        items = list(filters.apply(
            visible_content(actor).select_related("client").prefetch_related(
                "assignees", "networks", "client__network_handles"
            )
        ))
        columns = active_columns(membership.organization_id)
        kinds = {column.pk: ColumnKind(column.kind) for column in columns}
        can_edit = has_capability(actor, Capability.EDIT_CONTENT)
        can_approve = has_capability(actor, Capability.APPROVE_INTERNAL)
        can_schedule = has_capability(actor, Capability.SCHEDULE_CONTENT)
        approvers_by_client = approver_choices_by_client(
            membership.organization_id, {item.client_id for item in items}
        )
        seen = seen_counts([item.pk for item in items if item.state == ContentState.CLIENT_REVIEW.value])
        add_card_facts(items, approvers_by_client)
        for item in items:
            item.seen_by = seen.get(item.pk, 0)
            item.drop_targets = []
            item.can_drag = False
            item.approver_json = "[]"
            item.link_accounts_json = json.dumps([{"id": pk, "label": label} for pk, label in item.link_accounts])
            item.approved_already = item.state in APPROVED_LIKE_STATES
            for column in drop_targets(
                item.state, item.column_id, columns,
                can_edit=can_edit, can_approve=can_approve, can_schedule=can_schedule,
            ):
                target_kind = kinds[column.pk]
                item.drop_targets.append(str(column.pk))
                if target_kind is ColumnKind.APPROVED:
                    item.approver_json = json.dumps(
                        [{"id": str(pk), "label": email} for pk, email in approvers_by_client[item.client_id]]
                    )
            item.can_drag = bool(item.drop_targets)
            item.drop_targets = " ".join(item.drop_targets)

        placed = defaultdict(list)
        unset = []
        for item in items:
            if item.column_id in kinds:
                placed[item.column_id].append(item)
            else:
                unset.append(item)
        today = company_today(membership.organization)
        context["filters"] = filters
        context["board_columns"] = []
        for column in columns:
            column_items = placed[column.pk]
            folders = _month_folders(column_items, kinds[column.pk], membership.organization, today)
            # A flat column pages through its cards (Igor, 2026-12-28); a month-folded column keeps its months.
            shown = column_items if folders is not None else paged(
                self.request, column_items, f"col_{column.pk}_page", LIST_PAGE_SIZE
            )
            context["board_columns"].append({
                "pk": column.pk, "label": column_label(column), "kind": kinds[column.pk].value,
                "items": shown, "total": len(column_items), "folders": folders,
            })
        context["unset_items"] = unset
        # D-132 / SCR-044: a board with no post (and no filter applied) shows the empty state with a button.
        context["board_empty"] = not items and not filters.active
        context["move_form_url"] = reverse("content_move", args=["00000000-0000-0000-0000-000000000000"])
        return context


class ContentDeleteView(CapabilityRequiredMixin, View):
    """Delete a post (DAT-007). Its open tasks are canceled, with the facts of the deletion (Igor, 2026-12-23)."""

    required_capability = Capability.EDIT_CONTENT
    http_method_names = ["post"]

    def post(self, request, pk):
        get_object_or_404(visible_content(actor_for(request.membership)), pk=pk)
        deleted = run_action(
            request,
            lambda: build_content_service().delete(actor_for(request.membership), pk),
            success_message="Post deleted. Its open tasks are canceled.",
        )
        if deleted:
            return redirect("content_list")
        return redirect("content_detail", pk=pk)


class ContentDuplicateView(CapabilityRequiredMixin, View):
    """Start a new draft from the latest text of an existing piece (CAL-004)."""

    required_capability = Capability.CREATE_CONTENT
    http_method_names = ["post"]

    def post(self, request, pk):
        original = get_object_or_404(visible_content(actor_for(request.membership)), pk=pk)
        latest = original.versions.order_by("-number").first()
        result = {}

        def duplicate():
            result["id"] = build_content_service().create(
                actor_for(request.membership),
                client_id=original.client_id,
                title=f"{original.title} ({gettext('copy')})"[:160],
                networks=[network.network for network in original.networks.all()],
                network_formats=original.formats_by_network,
                network_accounts=accounts_still_in_use(original),
                assignee_ids=list(original.assignees.values_list("pk", flat=True)),
                planned_for=original.planned_for,
                card_text=original.card_text,
                art_reference=original.art_reference,
                version=VersionData(
                    caption=latest.caption,
                    cta=latest.cta,
                    script=latest.script,
                    media_url=latest.media_url,
                ),
            )

        if not run_action(request, duplicate, success_message="Copy created as a draft."):
            return redirect("content_detail", pk=pk)
        return redirect("content_detail", pk=result["id"])
