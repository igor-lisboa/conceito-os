"""Client portal sections beyond approvals: calendar, results, files and contact (TD-26, POR-002).

Each one shows only what belongs to the client's own brands. Nothing internal:
no margins, no other clients, no internal notes.
"""

import datetime as dt
from collections import defaultdict

from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext
from django.views import View
from django.views.generic import TemplateView

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability
from apps.clients.models import BrandAsset
from apps.clients.queries import visible_clients
from apps.core.actors import actor_for
from apps.core.timezones import company_today
from apps.crm import documents
from apps.crm.document_views import print_page
from apps.production.queries import CLIENT_READS, visible_content
from apps.reports.models import EXPECTED_METRICS, MetricEntry, Platform
from apps.tasks.agenda import shift_month

from .general_chat import client_chats_for
from .review import client_state


class PortalCalendarView(CapabilityRequiredMixin, TemplateView):
    required_capability = Capability.ACCESS_PORTAL
    template_name = "portal/calendar.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = company_today(self.request.membership.organization)
        items = (
            visible_content(actor_for(self.request.membership))
            # Never a post the team took back to work on: it keeps its old time, and its title may be new (POR-029).
            .filter(state__in=CLIENT_READS, scheduled_for__gte=timezone.now() - dt.timedelta(days=1))
            .select_related("client")
            .order_by("scheduled_for")
        )
        by_day = defaultdict(list)
        for item in items:
            item.client_state = client_state(item)
            by_day[timezone.localdate(item.scheduled_for)].append(item)
        context.update({"today": today, "agenda": [(day, by_day[day]) for day in sorted(by_day)]})
        return context


class PortalResultsView(CapabilityRequiredMixin, TemplateView):
    """Monthly figures entered by the team for the client's brands. Missing values show as N/D.

    It opens on the latest month with a figure, and the arrows reach the others (POR-030, PROPOSAL).
    """

    required_capability = Capability.ACCESS_PORTAL
    template_name = "portal/results.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        clients = visible_clients(self.request.membership)
        this_month = company_today(self.request.membership.organization).replace(day=1)
        month = self._asked_month() or self._latest_month(clients, this_month) or this_month
        blocks = []
        for client in clients:
            values = {
                (entry.platform, entry.metric): entry.value
                for entry in MetricEntry.objects.filter(client=client, month=month)
            }
            rows = []
            for platform, metrics in EXPECTED_METRICS.items():
                for metric in metrics:
                    value = values.get((platform, metric.value))
                    rows.append(
                        {
                            "platform": Platform(platform).label,
                            "metric": gettext(metric.label),
                            "value": value if value is not None else "N/D",
                        }
                    )
            blocks.append({"client": client, "rows": rows})
        context.update({
            "month": month,
            "blocks": blocks,
            "previous_url": f"?month={shift_month(month, -1):%Y-%m}",
            "next_url": f"?month={shift_month(month, 1):%Y-%m}",
        })
        return context

    def _asked_month(self):
        try:
            asked = dt.datetime.strptime(self.request.GET.get("month", ""), "%Y-%m").date()
        except ValueError:
            return None
        return asked if 2000 <= asked.year <= 2100 else None

    @staticmethod
    def _latest_month(clients, this_month):
        entries = MetricEntry.objects.filter(client__in=clients, month__lte=this_month).order_by("-month")
        return entries.values_list("month", flat=True).first()


class PortalFilesView(CapabilityRequiredMixin, TemplateView):
    required_capability = Capability.ACCESS_PORTAL
    template_name = "portal/files.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        assets = BrandAsset.objects.filter(
            organization=self.request.membership.organization,
            client__in=visible_clients(self.request.membership),
        ).select_related("client")
        context["assets"] = assets
        context["documents"] = documents.portal_documents(self.request.membership)
        return context


class PortalDocumentView(CapabilityRequiredMixin, View):
    """A proposal or contract the team put in the portal, ready to read or save as PDF (ONB-021)."""

    required_capability = Capability.ACCESS_PORTAL

    def get(self, request, pk):
        document = get_object_or_404(documents.portal_documents(request.membership), pk=pk)
        return print_page(request, document, reverse("portal_files"))


class PortalContactView(CapabilityRequiredMixin, TemplateView):
    """The way to the general chat. The agency's email, when it has one, is for a first contact only (POR-031)."""

    required_capability = Capability.ACCESS_PORTAL
    template_name = "portal/contact.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        organization = self.request.membership.organization
        context["contact_email"] = organization.contact_email
        context["chat_clients"] = client_chats_for(actor_for(self.request.membership), organization).order_by("name")
        return context
