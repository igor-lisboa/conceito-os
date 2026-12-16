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
from .forms import (
    BrandAssetForm,
    ClientAdministrativeForm,
    ClientBriefingForm,
    ClientForm,
    ClientNetworksForm,
)
from .models import NETWORK_CHOICES, ClientNetworkHandle
from .queries import approvers, visible_clients


def _client_fields(data):
    """The form values the service takes, in one place for create and edit."""
    return {
        "name": data["name"],
        "email": data.get("email") or "",
        "contact_name": data.get("contact_name") or "",
        "phone": data.get("phone") or "",
        "niche": data.get("niche") or "",
        "company_name": data.get("company_name") or "",
        "legal_name": data.get("legal_name") or "",
        "cnpj": data.get("cnpj") or "",
        "address": data.get("address") or "",
        "cep": data.get("cep") or "",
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
        return queryset.prefetch_related("network_handles").order_by("name")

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


class ClientTabsMixin:
    """Shared by the three tabs of the client record (CLI-014): the tab bar and what the viewer may open."""

    tab = "general"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["tab"] = self.tab
        context["can_admin"] = has_capability(self.request.membership, Capability.EDIT_CLIENT_ADMIN)
        return context


class ClientUpdateView(ClientTabsMixin, CapabilityRequiredMixin, FormView):
    """The General tab of the client record (CLI-015), and the client-approval setting (CLI-010)."""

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
            "company_name": self.client_record.company_name,
            "legal_name": self.client_record.legal_name,
            "cnpj": self.client_record.cnpj,
            "address": self.client_record.address,
            "cep": self.client_record.cep,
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


class ClientNetworksView(ClientTabsMixin, CapabilityRequiredMixin, FormView):
    """The Social networks tab (CLI-016): a checkbox and a handle per network. Saved on its own."""

    tab = "networks"
    required_capability = Capability.CREATE_CLIENT
    template_name = "clients/client_networks.html"
    form_class = ClientNetworksForm

    def _load(self):
        self.client_record = get_object_or_404(visible_clients(self.request.membership), pk=self.kwargs["pk"])

    def get(self, request, *args, **kwargs):
        self._load()
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        self._load()
        return super().post(request, *args, **kwargs)

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "networks": NETWORK_CHOICES}

    def get_initial(self):
        rows = {row.network: row for row in ClientNetworkHandle.objects.filter(client=self.client_record)}
        initial = {}
        for code, _label in NETWORK_CHOICES:
            row = rows.get(code)
            initial[f"{code}_enabled"] = bool(row and row.enabled)
            initial[f"{code}_handle"] = row.handle if row else ""
        return initial

    def get_context_data(self, **kwargs):
        return super().get_context_data(client=self.client_record, **kwargs)

    def form_valid(self, form):
        handles = {
            code: (form.cleaned_data[f"{code}_enabled"], form.cleaned_data[f"{code}_handle"])
            for code, _label in NETWORK_CHOICES
        }
        saved = run_action(
            self.request,
            lambda: services.update_client_networks(self.request.membership, self.client_record, handles),
            success_message="Client saved.",
        )
        if not saved:
            return self.form_invalid(form)
        return redirect("client_detail", pk=self.client_record.pk)


class ClientAdministrativeView(ClientTabsMixin, CapabilityRequiredMixin, FormView):
    """The Administrative tab (CLI-017): owner only, and it can restore an archived client."""

    tab = "admin"
    required_capability = Capability.EDIT_CLIENT_ADMIN
    template_name = "clients/client_administrative.html"
    form_class = ClientAdministrativeForm

    def _load(self):
        # Archived clients are included: this tab is where an inactive client is turned back on.
        self.client_record = get_object_or_404(
            visible_clients(self.request.membership, include_archived=True), pk=self.kwargs["pk"]
        )

    def get(self, request, *args, **kwargs):
        self._load()
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        self._load()
        return super().post(request, *args, **kwargs)

    def get_initial(self):
        client = self.client_record
        return {
            "plan": client.plan,
            "monthly_fee": client.monthly_fee,
            "starts_on": client.starts_on,
            "contract_months": client.contract_months,
            "due_day": client.due_day,
            "contract": client.contract,
            "admin_notes": client.admin_notes,
            "active": client.archived_at is None,
        }

    def get_context_data(self, **kwargs):
        return super().get_context_data(client=self.client_record, **kwargs)

    def form_valid(self, form):
        data = form.cleaned_data
        saved = run_action(
            self.request,
            lambda: services.update_client_admin(
                self.request.membership,
                self.client_record,
                active=data["active"],
                **{name: data.get(name) for name in services.ADMIN_FIELDS},
            ),
            success_message="Client saved.",
        )
        if not saved:
            return self.form_invalid(form)
        return redirect("client_detail", pk=self.client_record.pk)
