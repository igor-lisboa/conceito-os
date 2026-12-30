from urllib.parse import quote, urlencode

from django.conf import settings
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import FormView, ListView, TemplateView

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.models import Role
from apps.accounts.permissions import Capability
from apps.clients.models import ClientBriefing
from apps.clients.queries import client_from_query
from apps.core import dashboard
from apps.core.pagination import LIST_PAGE_SIZE, paged
from apps.onboarding.models import Briefing
from apps.production.models import ContentItem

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

        context = dashboard.build(membership, request.user, client_from_query(request))
        # Today's lists are paged, so a busy day shows every post and task (Igor, 2026-12-28).
        context["posts"] = paged(request, context["posts"], "posts_page", LIST_PAGE_SIZE)
        context["tasks_today"] = paged(request, context["tasks_today"], "tasks_page", LIST_PAGE_SIZE)
        return render(request, "core/dashboard.html", context)


def _client_events_q(organization, client):
    """Events about one client: the client itself, its briefing, and its pieces (which record only the piece id)."""
    pieces = ContentItem._base_manager.filter(organization=organization, client=client).values("pk")
    briefings = ClientBriefing.objects.filter(organization=organization, client=client).values("pk")
    return (
        Q(entity_type="Client", entity_id=client.pk)
        | Q(entity_type="ClientBriefing", entity_id__in=briefings)
        | Q(entity_type="Briefing", entity_id__in=Briefing.objects.filter(client=client).values("pk"))
        | Q(entity_type="ContentItem", entity_id__in=pieces)
    )


class AuditLogView(CapabilityRequiredMixin, ListView):
    """What happened in the organization, newest first. Owners only (AUTH-020)."""

    required_capability = Capability.VIEW_AUDIT
    template_name = "core/audit.html"
    context_object_name = "events"
    paginate_by = 5  # UXC-10: five events a page (AUTH-020); a question for Igor, not changed here

    def get_queryset(self):
        organization = self.request.membership.organization
        queryset = AuditEvent.objects.filter(organization=organization).select_related("actor")
        # UXC-09: nothing is listed on arrival. Results come only after Filter, with a client and a date range.
        # The client alone is not a search: focus mode fills it in (D-173), and the dates are still missing.
        self.searched = bool(set(self.request.GET) - {"client"})
        self.filters = AuditFilterForm(
            self.request.GET if self.searched else None,
            organization=organization, initial={"client": self.request.GET.get("client")},
        )
        if not self.searched or not self.filters.is_valid():
            # Not searched yet, or an unknown "who" / a missing or wrong filter: nothing, rather than everything.
            return queryset.none()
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
        context["filtering"] = self.searched and any(self.request.GET.get(name) for name in names)
        context["searched"] = self.searched
        return context
