"""The team approvals screen (SCR-046, PRO-054, PRO-055; DLV-048).

Posts in Aprovação (waiting for the client), Ajuste (adjustment requested) and Aprovado (approved), as columns
or as one list, filtered by client, month and status. The links panel lists each client's approval link for
the people who may manage links (MANAGE_APPROVAL_LINKS); revoke, regenerate and history stay on the client record
(POR-019, POR-022). Only clients and posts this person may see appear (SEC-017).
"""

import datetime as dt
from collections import OrderedDict

from django import forms
from django.utils import timezone
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability, has_capability
from apps.clients.queries import visible_clients
from apps.core.actors import actor_for
from apps.core.pagination import LIST_PAGE_SIZE, paged
from apps.core.timezones import company_today, company_zone
from apps.portal import links as approval_links
from apps.portal.models import ApprovalLink
from apps.portal.review import friendly_day

from .domain.content import ApprovalDecision, ApprovalStage
from .domain.states import ContentState
from .models import Approval
from .planning import _month_start, _shift_month
from .queries import visible_content

VIEW_GRID = "grid"
VIEW_LIST = "list"

STATUS_WAITING = "waiting"
STATUS_ADJUSTMENT = "adjustment"
STATUS_APPROVED = "approved"
STATE_FOR_STATUS = {
    STATUS_WAITING: ContentState.CLIENT_REVIEW.value,
    STATUS_ADJUSTMENT: ContentState.CHANGES_REQUESTED.value,
    STATUS_APPROVED: ContentState.APPROVED.value,
}


class ApprovalsFilterForm(forms.Form):
    """Client, month of the post date and status. The URL keeps them; an empty field is no filter."""

    client = forms.ModelChoiceField(label=_("Client"), queryset=None, required=False, empty_label=_("All clients"))
    month = forms.CharField(
        label=_("Month"), required=False, max_length=7, widget=forms.TextInput(attrs={"type": "month"})
    )
    status = forms.ChoiceField(
        label=_("Status"),
        required=False,
        choices=[
            ("", _("All")),
            (STATUS_WAITING, _("Waiting for the client")),
            (STATUS_ADJUSTMENT, _("Adjustment requested")),
            (STATUS_APPROVED, _("Approved")),
        ],
    )

    def __init__(self, *args, membership, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["client"].queryset = visible_clients(membership)
        self.company_zone = company_zone(membership.organization)

    @property
    def active(self):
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
        if values.get("status"):
            queryset = queryset.filter(state=STATE_FOR_STATUS[values["status"]])
        return queryset


def latest_adjustments(content_ids):
    """The last adjustment message of each post (POR-014, PRO-054): "Adjustment requested: …" on the card."""
    if not content_ids:
        return {}
    rows = Approval.objects.filter(
        content_id__in=content_ids,
        stage=ApprovalStage.CLIENT.value,
        decision=ApprovalDecision.CHANGES_REQUESTED.value,
    ).order_by("created_at", "id")
    return {row.content_id: row.comment for row in rows}


def link_rows(clients, request=None):
    """One row per client with the status of its current approval link (PRO-055). Revoked links are not current."""
    current = {}
    for link in ApprovalLink.objects.filter(client__in=clients, revoked_at__isnull=True).order_by("-created_at"):
        current.setdefault(link.client_id, link)
    now = timezone.now()
    labels = {
        approval_links.STATUS_ACTIVE: gettext("Link active"),
        approval_links.STATUS_EXPIRED: gettext("Link expired"),
    }
    # `url` is set only while the link works; `action` is what the page offers otherwise.
    rows = []
    for client in clients:
        link = current.get(client.pk)
        if link is None:
            status_label, url = gettext("No link"), ""
        else:
            status = approval_links.status_of(link, client, now)
            status_label = labels.get(status, gettext("No link"))
            url = approval_links.link_url(link, request) if status == approval_links.STATUS_ACTIVE else ""
        rows.append({"client": client, "status_label": status_label, "url": url, "had_link": link is not None})
    return rows


class ApprovalsView(CapabilityRequiredMixin, TemplateView):
    required_capability = Capability.ACCESS_INTERNAL
    template_name = "production/approvals.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = self.request.membership
        actor = actor_for(membership)
        filters = ApprovalsFilterForm(self.request.GET or None, membership=membership)
        states = list(STATE_FOR_STATUS.values())
        queryset = filters.apply(
            visible_content(actor).filter(state__in=states).select_related("client").prefetch_related("networks")
        )
        items = list(queryset.order_by("planned_for", "created_at"))
        changed = [item.pk for item in items if item.state == ContentState.CHANGES_REQUESTED.value]
        adjustments = latest_adjustments(changed)
        today = company_today(membership.organization)
        zone = company_zone(membership.organization)
        for item in items:
            when = item.planned_for.astimezone(zone).date() if item.planned_for else None
            item.day_label = friendly_day(when, today)
            item.adjustment = adjustments.get(item.pk, "")

        columns = OrderedDict(
            (
                (STATUS_WAITING, {"label": gettext("Waiting for the client"), "key": "client",
                                  "empty": gettext("No post is waiting for the client.")}),
                (STATUS_ADJUSTMENT, {"label": gettext("Adjustment"), "key": "changes",
                                     "empty": gettext("No adjustment has been requested.")}),
                (STATUS_APPROVED, {"label": gettext("Approved"), "key": "approved",
                                   "empty": gettext("No approved post yet.")}),
            )
        )
        # Each column counts all its posts and pages through them on its own (Igor, 2026-12-28).
        for status, column in columns.items():
            matching = [item for item in items if item.state == STATE_FOR_STATUS[status]]
            column["total"] = len(matching)
            column["items"] = paged(self.request, matching, f"{status}_page", LIST_PAGE_SIZE)

        view_mode = self.request.GET.get("view", VIEW_GRID)
        if view_mode not in (VIEW_GRID, VIEW_LIST):
            view_mode = VIEW_GRID

        can_manage_links = has_capability(membership, Capability.MANAGE_APPROVAL_LINKS)
        clients = visible_clients(membership).order_by("name") if can_manage_links else []
        chosen = filters.cleaned_data.get("client") if filters.is_bound and filters.is_valid() else None
        if can_manage_links and chosen:
            clients = clients.filter(pk=chosen.pk)  # the links follow the client filter, like the posts
        clients = list(clients)
        query = self.request.GET.copy()
        query.pop("view", None)
        status_labels = {STATE_FOR_STATUS[status]: column["label"] for status, column in columns.items()}
        for item in items:
            item.status_label = status_labels.get(item.state, "")
        context.update({
            "base_query": query.urlencode(),
            "filters": filters,
            "filters_active": filters.active,
            "view_mode": view_mode,
            "columns": list(columns.values()),
            "items": paged(self.request, items, "list_page", LIST_PAGE_SIZE),
            "any_items": bool(items),
            "can_manage_links": can_manage_links,
            "link_rows": link_rows(clients, self.request),
        })
        return context
