from urllib.parse import quote, urlencode

from django.conf import settings
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import F, Q
from django.db.models.functions import TruncDate
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import FormView, ListView, TemplateView

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.models import Role
from apps.accounts.permissions import Capability
from apps.clients.models import ClientBriefing
from apps.clients.queries import visible_clients
from apps.core.timezones import company_today
from apps.production.domain.states import ContentState
from apps.production.models import ContentItem
from apps.production.queries import visible_content
from apps.tasks.queries import visible_tasks

from .actors import actor_for
from .forms import AuditFilterForm, ContactForm
from .models import AuditEvent


class LandingView(TemplateView):
    template_name = "core/landing.html"
    extra_context = {"public_page": True}


class ContactView(FormView):
    template_name = "core/contact.html"
    form_class = ContactForm
    extra_context = {"public_page": True}

    def form_valid(self, form):
        data = form.cleaned_data
        interest = dict(form.fields["interest"].choices)[data["interest"]]
        body = "\n".join([
            _("Your name") + ": " + data["name"],
            _("Your email") + ": " + data["email"],
            _("Company or brand") + ": " + data["company"],
            _("How can we help?") + ": " + str(interest),
            "", data["message"],
        ])
        query = urlencode({
            "subject": _("Let's talk about your project") + " · " + data["company"],
            "body": body,
        }, quote_via=quote)
        mailto = "mailto:" + quote(settings.CONTACT_EMAIL, safe="@.") + "?" + query
        return self.render_to_response(self.get_context_data(
            form=form, mailto=mailto, contact_email=settings.CONTACT_EMAIL, interest_label=interest,
        ))


class HomeView(LoginRequiredMixin, View):
    """Client users go to their portal; everyone else gets the internal dashboard."""

    def get(self, request):
        membership = request.membership
        if membership is None:
            # A platform administrator starts from the company list (D-49); anyone else has no access yet.
            if request.user.is_superuser:
                return redirect("organization_list")
            return render(request, "core/no_organization.html", status=403)
        if membership.role == Role.CLIENT:
            return redirect("portal_list")

        content = visible_content(actor_for(membership))
        today = company_today(membership.organization)
        counts = {
            "internal_review": content.filter(state=ContentState.INTERNAL_REVIEW).count(),
            "client_review": content.filter(state=ContentState.CLIENT_REVIEW).count(),
            "scheduled": content.filter(state=ContentState.SCHEDULED).count(),
            "failed": content.filter(state=ContentState.FAILED).count(),
        }
        # Productivity (D-37, 8b): of the pieces published with a planned date, the share
        # published on that planned day. Nothing to measure yet means no data, never a made-up figure.
        planned = content.filter(planned_for__isnull=False, published_at__isnull=False)
        planned_total = planned.count()
        published_on_time = planned.annotate(
            published_day=TruncDate("published_at"), planned_day=TruncDate("planned_for"),
        ).filter(published_day=F("planned_day")).count()
        kpis = {
            "active_clients": visible_clients(membership).count(),
            "pending_approvals": counts["internal_review"] + counts["client_review"],
            "scheduled": counts["scheduled"],
            "productivity": round(100 * published_on_time / planned_total) if planned_total else None,
        }
        my_day = visible_tasks(membership).filter(
            owner=request.user, done_at__isnull=True, due_date__lte=today,
        ).order_by("due_date", "id")[:5]
        operations = {
            "publications_today": content.filter(planned_for__date=today).count(),
            "in_production": content.filter(state=ContentState.IN_PRODUCTION).count(),
        }
        return render(request, "core/dashboard.html", {
            "counts": counts, "kpis": kpis, "my_day": my_day, "operations": operations,
        })


def _client_events_q(organization, client):
    """Events about one client: the client itself, its briefing, and its pieces (which record only the piece id)."""
    pieces = ContentItem._base_manager.filter(organization=organization, client=client).values("pk")
    briefings = ClientBriefing.objects.filter(organization=organization, client=client).values("pk")
    return (
        Q(entity_type="Client", entity_id=client.pk)
        | Q(entity_type="ClientBriefing", entity_id__in=briefings)
        | Q(entity_type="ContentItem", entity_id__in=pieces)
    )


class AuditLogView(CapabilityRequiredMixin, ListView):
    """What happened in the organization, newest first. Owners only (AUTH-020)."""

    required_capability = Capability.VIEW_AUDIT
    template_name = "core/audit.html"
    context_object_name = "events"
    paginate_by = 50

    def get_queryset(self):
        organization = self.request.membership.organization
        queryset = AuditEvent.objects.filter(organization=organization).select_related("actor")
        self.filters = AuditFilterForm(self.request.GET or None, organization=organization)
        if not self.filters.is_valid():
            # An unknown "who" matches nothing, rather than silently showing everything.
            return queryset.none() if self.filters.errors else queryset
        data = self.filters.cleaned_data
        action = data.get("action", "").strip()
        if data.get("who"):
            queryset = queryset.filter(actor=data["who"])
        if data.get("client"):
            queryset = queryset.filter(_client_events_q(organization, data["client"]))
        if action:
            queryset = queryset.filter(action__startswith=action)
        if data.get("date_from"):
            queryset = queryset.filter(created_at__date__gte=data["date_from"])
        if data.get("date_to"):
            queryset = queryset.filter(created_at__date__lte=data["date_to"])
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filters"] = self.filters
        names = ("who", "client", "action", "date_from", "date_to")
        context["filtering"] = any(self.request.GET.get(name) for name in names)
        return context
