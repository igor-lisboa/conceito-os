"""Calendar, production board and duplicating a piece (TD-04, TD-05, CAL-004).

Views for planning the work. They reuse visible_content, so what a person sees here
is the same as in the rest of the app.
"""

import calendar
import datetime as dt
import json
from collections import defaultdict

from django import forms
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import TemplateView

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.models import Membership
from apps.accounts.permissions import Capability, has_capability
from apps.clients.queries import visible_clients
from apps.core.actors import actor_for
from apps.core.choices import translated_choices
from apps.core.http import run_action
from apps.core.timezones import company_today, company_zone
from apps.tasks.queries import visible_tasks

from .board import client_approver_choices, drop_targets
from .board_settings import active_columns, column_label
from .composition import build_content_service
from .domain.board import ColumnKind
from .domain.content import Network, VersionData
from .domain.states import ContentState
from .forms import with_client_approval
from .queries import visible_content


def _month_start(text):
    try:
        year, month = (int(part) for part in text.split("-"))
        return dt.date(year, month, 1)
    except (ValueError, AttributeError):
        return None


def _shift_month(day, months):
    index = day.year * 12 + (day.month - 1) + months
    return dt.date(index // 12, index % 12 + 1, 1)


# Calendar status (CAL-012): one emoji and one colour per stage, so the grid reads at a glance.
# The full label is still in the entry for screen readers and in the legend. Colours are
# set in web/static/css/app.css (.status-<key>).
CONTENT_STATUS_ICONS = {
    ContentState.DRAFT: ("📝", "draft"),
    # Work columns share one colour (D-84, answer 3A, DSG-016); the icon and label tell them apart.
    ContentState.PLANNED: ("🗓️", "production"),
    ContentState.IN_PRODUCTION: ("🛠️", "production"),
    ContentState.INTERNAL_REVIEW: ("👀", "production"),
    ContentState.CLIENT_REVIEW: ("⏳", "client"),
    ContentState.CHANGES_REQUESTED: ("↩️", "changes"),
    ContentState.APPROVED: ("✅", "approved"),
    ContentState.SCHEDULED: ("🕒", "scheduled"),
    ContentState.PUBLISHED: ("🚀", "published"),
    ContentState.FAILED: ("⚠️", "failed"),
}

TASK_STATUS_ICONS = {"open": ("🔲", "open"), "done": ("✔️", "done"), "overdue": ("🔴", "overdue")}


def _set_content_status(item):
    state = ContentState(item.state)
    item.status_icon, item.status_key = CONTENT_STATUS_ICONS[state]
    item.status_label = gettext(state.label)
    return item


def calendar_legend():
    """What each calendar icon and colour means, in the person's language."""
    labels = dict(translated_choices(ContentState))
    content = [
        {"icon": icon, "key": key, "label": labels[state.value]}
        for state, (icon, key) in CONTENT_STATUS_ICONS.items()
    ]
    tasks = [
        {"icon": TASK_STATUS_ICONS["open"][0], "key": "open", "label": gettext("Open task")},
        {"icon": TASK_STATUS_ICONS["done"][0], "key": "done", "label": gettext("Done")},
        {"icon": TASK_STATUS_ICONS["overdue"][0], "key": "overdue", "label": gettext("Overdue")},
    ]
    return content, tasks


class PlanningFilterForm(forms.Form):
    """Filters for the calendar and the board (CAL-001). The URL keeps them; an empty field is no filter."""

    client = forms.ModelChoiceField(label=_("Client"), queryset=None, required=False)
    network = forms.ChoiceField(label=_("Network"), choices=[], required=False)
    # Posts filter by assignee; tasks, which have one owner, filter by the same person (CAL-021).
    assignee = forms.ModelChoiceField(label=_("Assignee"), queryset=None, required=False)
    state = forms.ChoiceField(label=_("State"), choices=[], required=False)
    campaign = forms.ModelChoiceField(label=_("Campaign"), queryset=None, required=False)
    # The board filters by the month of the post date (PRO-033, DLV-036); the calendar has its own month.
    month = forms.CharField(
        label=_("Month"), required=False, max_length=7, widget=forms.TextInput(attrs={"type": "month"})
    )

    def __init__(self, *args, membership, show_state=False, show_month=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["client"].queryset = visible_clients(membership)
        from apps.production.forms import _visible_campaigns

        self.fields["campaign"].queryset = _visible_campaigns(membership)
        self.fields["network"].choices = [("", _("All"))] + translated_choices(Network)
        # Assignees are people of this organization only (tenant isolation).
        self.fields["assignee"].queryset = get_user_model().objects.filter(
            id__in=Membership.objects.filter(organization=membership.organization).values("user_id")
        )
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


def _calendar_tasks(membership, filters, month):
    """Tasks due in the month, shown on the calendar with their status (open, done or overdue).

    Tasks have no channel, stage or campaign, so those filters leave them out. Client and owner
    filters apply to them.
    """
    values = filters.cleaned_data if filters.is_valid() else {}
    if any(values.get(name) for name in ("network", "state", "campaign")):
        return []
    queryset = visible_tasks(membership).filter(
        due_date__gte=month, due_date__lt=_shift_month(month, 1)
    ).select_related("client", "owner")
    if values.get("client"):
        queryset = queryset.filter(client=values["client"])
    if values.get("assignee"):
        queryset = queryset.filter(owner=values["assignee"])

    today = company_today(membership.organization)
    tasks = list(queryset)
    for task in tasks:
        task.kind = "task"
        task.sort_time = dt.time.min
        task.is_planned = False
        task.can_move = False
        if task.done_at is not None:
            task.status_label, task.status_key = gettext("Done"), "done"
        elif task.due_date < today:
            task.status_label, task.status_key = gettext("Overdue"), "overdue"
        else:
            task.status_label, task.status_key = gettext("Open"), "open"
        task.status_icon = TASK_STATUS_ICONS[task.status_key][0]
    return tasks


class ContentCalendarView(CapabilityRequiredMixin, TemplateView):
    """Scheduled pieces by day. A grid for wide screens and an agenda list for phones."""

    required_capability = Capability.ACCESS_INTERNAL
    template_name = "production/calendar.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = self.request.membership
        actor = actor_for(membership)
        filters = PlanningFilterForm(self.request.GET or None, membership=membership, show_state=True)
        today = company_today(membership.organization)
        month = _month_start(self.request.GET.get("month", "")) or today.replace(day=1)

        # Local time boundaries, so "a day" means the organization's day.
        start = timezone.make_aware(dt.datetime.combine(month, dt.time.min))
        end = timezone.make_aware(dt.datetime.combine(_shift_month(month, 1), dt.time.min))
        scheduled = visible_content(actor).filter(scheduled_for__gte=start, scheduled_for__lt=end)
        # Planned pieces without a schedule yet (PRO-015). Published pieces keep their schedule, so they are excluded.
        planned = visible_content(actor).filter(
            planned_for__gte=start, planned_for__lt=end, scheduled_for__isnull=True
        )
        scheduled = filters.apply(scheduled)
        planned = with_client_approval(filters.apply(planned))

        by_day = defaultdict(list)
        for item in scheduled.select_related("client"):
            item.kind = "content"
            item.display_at = item.scheduled_for
            item.sort_time = timezone.localtime(item.display_at).time()
            item.is_planned = False
            item.can_move = False
            _set_content_status(item)
            by_day[timezone.localdate(item.display_at)].append(item)
        for item in planned.select_related("client"):
            item.kind = "content"
            item.display_at = item.planned_for
            item.sort_time = timezone.localtime(item.display_at).time()
            item.is_planned = True
            # A move that would remove a client approval goes through the piece page, where it is confirmed.
            item.can_move = (
                item.state not in (ContentState.SCHEDULED, ContentState.PUBLISHED) and not item.client_approved
            )
            _set_content_status(item)
            by_day[timezone.localdate(item.display_at)].append(item)
        for task in _calendar_tasks(membership, filters, month):
            by_day[task.due_date].append(task)
        for day_items in by_day.values():
            day_items.sort(key=lambda item: item.sort_time)

        weeks = [
            [{"date": day, "items": by_day.get(day, []), "in_month": day.month == month.month} for day in week]
            for week in calendar.Calendar(firstweekday=0).monthdatescalendar(month.year, month.month)
        ]
        legend_content, legend_tasks = calendar_legend()
        context.update(
            {
                "filters": filters,
                "month": month,
                "legend_content": legend_content,
                "legend_tasks": legend_tasks,
                "previous_month": _shift_month(month, -1).strftime("%Y-%m"),
                "next_month": _shift_month(month, 1).strftime("%Y-%m"),
                "weeks": weeks,
                "agenda": [(day, by_day[day]) for day in sorted(by_day)],
                "weekday_names": [gettext(name) for name in _weekday_names()],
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
        filters = PlanningFilterForm(self.request.GET or None, membership=membership, show_month=True)
        items = list(filters.apply(
            visible_content(actor).select_related("client").prefetch_related("assignees", "networks")
        ))
        columns = active_columns(membership.organization_id)
        kinds = {column.pk: ColumnKind(column.kind) for column in columns}
        can_edit = has_capability(actor, Capability.EDIT_CONTENT)
        can_approve = has_capability(actor, Capability.APPROVE_INTERNAL)
        can_schedule = has_capability(actor, Capability.SCHEDULE_CONTENT)
        approvers_by_client = {}
        for item in items:
            item.drop_targets = []
            item.can_drag = False
            item.approver_json = "[]"
            item.approved_already = item.state in APPROVED_LIKE_STATES
            for column in drop_targets(
                item.state, item.column_id, columns,
                can_edit=can_edit, can_approve=can_approve, can_schedule=can_schedule,
            ):
                target_kind = kinds[column.pk]
                item.drop_targets.append(str(column.pk))
                if target_kind is ColumnKind.APPROVED:
                    if item.client_id not in approvers_by_client:
                        approvers_by_client[item.client_id] = client_approver_choices(
                            membership.organization_id, item.client_id
                        )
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
        context["board_columns"] = [
            {"pk": column.pk, "label": column_label(column), "kind": kinds[column.pk].value,
             "items": placed[column.pk],
             "folders": _month_folders(placed[column.pk], kinds[column.pk], membership.organization, today)}
            for column in columns
        ]
        context["unset_items"] = unset
        context["move_form_url"] = reverse("content_move", args=["00000000-0000-0000-0000-000000000000"])
        return context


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
                content_format=original.content_format,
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
