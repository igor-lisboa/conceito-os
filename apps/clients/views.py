from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils.translation import gettext
from django.views.generic import CreateView, DetailView, FormView, ListView, UpdateView

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability, has_capability
from apps.core.actors import actor_for
from apps.core.http import run_action
from apps.production.queries import visible_content

from . import services
from .forms import BrandAssetForm, ClientBriefingForm, ClientForm
from .queries import approvers, visible_clients


def _client_fields(data):
    """The form values the service takes, in one place for create and edit."""
    return {
        "name": data["name"],
        "email": data.get("email") or "",
        "contact_name": data.get("contact_name") or "",
        "phone": data.get("phone") or "",
        "niche": data.get("niche") or "",
        "logo_url": data.get("logo_url") or "",
        "client_approval_required": data["client_approval_required"],
        "approval_mode": data["approval_mode"],
        "approval_minimum": 1 if data.get("approval_minimum") is None else data["approval_minimum"],
    }


STATUS_FILTERS = ("all", "active", "inactive")


class ClientListView(CapabilityRequiredMixin, ListView):
    """Client list with counters, one search box and All / Active / Inactive chips (DLV-020, CLI-009, CLI-013).

    Inactive means archived (G-31). Everything starts from visible_clients, so the client wall holds.
    """

    required_capability = Capability.ACCESS_INTERNAL
    template_name = "clients/client_list.html"
    context_object_name = "clients"

    def _status(self):
        value = self.request.GET.get("status", "all")
        return value if value in STATUS_FILTERS else "all"

    def _query(self):
        return (self.request.GET.get("q") or "").strip()

    def get_queryset(self):
        queryset = visible_clients(self.request.membership, include_archived=True)
        status = self._status()
        if status == "active":
            queryset = queryset.filter(archived_at__isnull=True)
        elif status == "inactive":
            queryset = queryset.filter(archived_at__isnull=False)
        query = self._query()
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query) | Q(contact_name__icontains=query) | Q(niche__icontains=query)
            )
        return queryset.order_by("name")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        everything = visible_clients(self.request.membership, include_archived=True)
        context["can_edit"] = has_capability(self.request.membership, Capability.CREATE_CLIENT)
        context["counts"] = {
            "total": everything.count(),
            "active": everything.filter(archived_at__isnull=True).count(),
            "inactive": everything.filter(archived_at__isnull=False).count(),
        }
        context["status"] = self._status()
        context["query"] = self._query()
        context["filtered"] = bool(self._query()) or self._status() != "all"
        return context


class ClientCreateView(CapabilityRequiredMixin, FormView):
    required_capability = Capability.CREATE_CLIENT
    template_name = "clients/client_form.html"
    form_class = ClientForm
    success_url = reverse_lazy("client_list")

    def form_valid(self, form):
        created = run_action(
            self.request,
            lambda: services.create_client(
                self.request.membership,
                **_client_fields(form.cleaned_data),
            ),
            success_message="Client created.",
        )
        return super().form_valid(form) if created else self.form_invalid(form)


class ClientDetailView(CapabilityRequiredMixin, DetailView):
    required_capability = Capability.ACCESS_INTERNAL
    template_name = "clients/client_detail.html"

    def get_queryset(self):
        return visible_clients(self.request.membership)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["content_items"] = visible_content(actor_for(self.request.membership)).filter(client=self.object)
        # The people who can approve this brand's content: end-client members with access to it.
        context["contacts"] = approvers(self.object).select_related("user")
        context["can_edit"] = has_capability(self.request.membership, Capability.CREATE_CLIENT)
        context["can_manage_team"] = has_capability(self.request.membership, Capability.MANAGE_TEAM)
        return context


class BriefingUpdateView(CapabilityRequiredMixin, UpdateView):
    required_capability = Capability.EDIT_BRIEFING
    template_name = "clients/briefing_form.html"
    form_class = ClientBriefingForm

    def get_object(self, queryset=None):
        # Out-of-scope clients get 404, the same as clients that do not exist.
        client = get_object_or_404(visible_clients(self.request.membership), pk=self.kwargs["pk"])
        return client.briefing

    def form_valid(self, form):
        # Saving goes through the service so the change is audited.
        saved = run_action(
            self.request,
            lambda: services.update_briefing(self.request.membership, self.object.client, **form.cleaned_data),
            success_message="Briefing saved.",
        )
        if not saved:
            return self.form_invalid(form)
        return redirect("client_detail", pk=self.object.client_id)


class AssetCreateView(CapabilityRequiredMixin, CreateView):
    """Add a link to the brand library (CLI-007). Files stay where they are."""

    required_capability = Capability.EDIT_BRIEFING
    template_name = "clients/asset_form.html"
    form_class = BrandAssetForm

    def dispatch(self, request, *args, **kwargs):
        # Out-of-scope clients get 404 before any form work.
        if request.user.is_authenticated:
            self.client_record = get_object_or_404(visible_clients(request.membership), pk=kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        return super().get_context_data(client_record=self.client_record, **kwargs)

    def form_valid(self, form):
        form.instance.organization = self.request.membership.organization
        form.instance.client = self.client_record
        messages.success(self.request, gettext("Link added to the library."))
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("client_detail", args=[self.client_record.pk])


class ClientUpdateView(CapabilityRequiredMixin, FormView):
    """Edit a client's name and its client-approval setting (CLI-010)."""

    required_capability = Capability.CREATE_CLIENT
    template_name = "clients/client_form.html"
    form_class = ClientForm

    def _load(self):
        # Runs after the capability check (in the mixin), so a person without the right role gets 403.
        # Out-of-scope clients get 404 before any form work.
        self.client_record = get_object_or_404(visible_clients(self.request.membership), pk=self.kwargs["pk"])

    def get(self, request, *args, **kwargs):
        self._load()
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        self._load()
        return super().post(request, *args, **kwargs)

    def get_initial(self):
        return {
            "name": self.client_record.name,
            "email": self.client_record.email,
            "contact_name": self.client_record.contact_name,
            "phone": self.client_record.phone,
            "niche": self.client_record.niche,
            "logo_url": self.client_record.logo_url,
            "client_approval_required": self.client_record.client_approval_required,
            "approval_mode": self.client_record.approval_mode,
            "approval_minimum": self.client_record.approval_minimum,
        }

    def get_form_kwargs(self):
        # The most people in "a set number" is the number with access to this client (CLI-010).
        return {**super().get_form_kwargs(), "approver_count": approvers(self.client_record).count()}

    def get_context_data(self, **kwargs):
        return super().get_context_data(client=self.client_record, **kwargs)

    def form_valid(self, form):
        saved = run_action(
            self.request,
            lambda: services.update_client(
                self.request.membership,
                self.client_record,
                **_client_fields(form.cleaned_data),
            ),
            success_message="Client saved.",
        )
        if not saved:
            return self.form_invalid(form)
        return redirect("client_detail", pk=self.client_record.pk)
