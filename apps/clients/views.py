from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views.generic import CreateView, DetailView, FormView, ListView, View

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability, has_capability
from apps.core.actors import actor_for
from apps.core.breadcrumbs import crumbs
from apps.core.currency import company_currencies
from apps.core.http import run_action
from apps.core.pagination import LIST_PAGE_SIZE, paged
from apps.core.timezones import company_today
from apps.finance import client_fee
from apps.portal import links as approval_links
from apps.production.queries import visible_content
from apps.tasks.queries import visible_tasks

from . import services
from .campaigns import ACTIVE, UPCOMING, campaigns_by_moment
from .forms import (
    BrandAssetForm,
    ClientAdministrativeForm,
    ClientForm,
    ClientNetworksForm,
)
from .models import NETWORK_CHOICES, Client, ClientNetworkHandle, XrayActionItem
from .queries import approvers, client_from_query, visible_clients
from .services import brand_xray_of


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
        "country": data.get("country") or "BR",
        "address": data.get("address") or "",
        "postal_code": data.get("postal_code") or "",
        "logo_url": data.get("logo_url") or "",
        "client_approval_required": data["client_approval_required"],
        "approval_mode": data["approval_mode"],
        "approval_minimum": 1 if data.get("approval_minimum") is None else data["approval_minimum"],
        "approval_without_login": bool(data.get("approval_without_login")),
        "link_expires": bool(data.get("link_expires")),
        "link_valid_days": 30 if data.get("link_valid_days") is None else data["link_valid_days"],
    }


STATUS_FILTERS = ("all", "active", "inactive")


class ClientListView(CapabilityRequiredMixin, ListView):
    """Client list with counters, one search box and All / Active / Inactive chips (DLV-020, CLI-009, CLI-013).

    Inactive means archived (G-31). Everything starts from visible_clients, so the client wall holds.
    """

    required_capability = Capability.ACCESS_INTERNAL
    template_name = "clients/client_list.html"
    context_object_name = "clients"
    paginate_by = LIST_PAGE_SIZE  # Igor, 2026-12-28: a big agency sees every client, a page at a time.

    def _status(self):
        value = self.request.GET.get("status", "all")
        return value if value in STATUS_FILTERS else "all"

    def _query(self):
        return (self.request.GET.get("q") or "").strip()

    def get_queryset(self):
        queryset = visible_clients(self.request.membership, include_archived=True)
        self.only_client = client_from_query(self.request)
        if self.only_client:
            queryset = queryset.filter(pk=self.only_client.pk)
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
        context["can_see_accounts"] = has_capability(self.request.membership, Capability.EDIT_BRIEFING)  # D-187
        context["counts"] = {
            "total": everything.count(),
            "active": everything.filter(archived_at__isnull=True).count(),
            "inactive": everything.filter(archived_at__isnull=False).count(),
        }
        context["only_client"] = self.only_client
        context["status"] = self._status()
        context["query"] = self._query()
        context["filtered"] = bool(self._query()) or self._status() != "all"
        return context


class ClientCreateView(CapabilityRequiredMixin, FormView):
    required_capability = Capability.CREATE_CLIENT
    template_name = "clients/client_form.html"
    form_class = ClientForm
    success_url = reverse_lazy("client_list")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["breadcrumbs"] = crumbs((_("Clients"), reverse("client_list")), (_("New client"), None))
        return context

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
        context["breadcrumbs"] = crumbs(
            (_("Clients"), reverse("client_list")),
            (self.object.name, None),
        )
        # Each long list has its own page (Igor, 2026-12-28): a big client shows all of its information.
        request = self.request
        content = visible_content(actor_for(request.membership)).filter(client=self.object).order_by(
            "-updated_at", "-id"
        )
        context["content_page"] = paged(request, content, "content_page")
        # The people who can approve this brand's content: end-client members with access to it.
        contacts = approvers(self.object).select_related("user").order_by("created_at", "pk")
        context["contacts_page"] = paged(request, contacts, "people_page")
        groups = campaigns_by_moment(self.object, company_today(request.membership.organization))
        context["open_campaigns"] = groups[ACTIVE] + groups[UPCOMING]
        context["can_create"] = has_capability(request.membership, Capability.CREATE_CONTENT)
        context["can_add_campaign"] = context["can_create"]
        context["library_page"] = paged(request, self.object.assets.order_by("kind", "title", "pk"), "library_page")
        context["can_edit"] = has_capability(self.request.membership, Capability.CREATE_CLIENT)
        # The Social networks tab is not for freelancers (role matrix, D-67); they see the accounts on their own posts.
        context["can_see_accounts"] = has_capability(self.request.membership, Capability.EDIT_BRIEFING)
        context["can_manage_team"] = has_capability(self.request.membership, Capability.MANAGE_TEAM)
        context["can_manage_links"] = has_capability(self.request.membership, Capability.MANAGE_APPROVAL_LINKS)
        if context["can_manage_links"]:
            context.update(self._approval_link_panel())
        return context

    def _approval_link_panel(self):
        """The approval link panel (DLV-040): the current link with its address, and every past link (POR-022)."""
        labels = {
            approval_links.STATUS_ACTIVE: gettext("Active"),
            approval_links.STATUS_EXPIRED: gettext("Expired"),
            approval_links.STATUS_REVOKED: gettext("Revoked"),
        }
        # The current link is the newest one not revoked; it is found in the database, not in a page.
        current_link = approval_links.history_links(self.request.membership, self.object).filter(
            revoked_at__isnull=True
        ).first()
        current = (current_link, approval_links.status_of(current_link, self.object, timezone.now())) \
            if current_link is not None else None
        approval = None
        if current is not None:
            link, status = current
            approval = {
                "status": status,
                "status_label": labels[status],
                "expires": approval_links.expires_at(link, self.object),
                "url": approval_links.link_url(link, self.request) if status == approval_links.STATUS_ACTIVE else "",
            }
        links_page = paged(
            self.request, approval_links.history_links(self.request.membership, self.object), "links_page"
        )
        links_page.object_list = [
            {
                "created_at": link.created_at,
                "created_by": link.created_by.email if link.created_by else "",
                "status_label": labels[status],
                "revoked_at": link.revoked_at,
                "revoked_by": link.revoked_by.email if link.revoked_by else "",
            }
            for link, status in approval_links.with_status(links_page.object_list, self.object)
        ]
        access_page = paged(
            self.request, approval_links.access_log(self.request.membership, self.object), "access_page"
        )
        access_page.object_list = [
            {
                "at": access.at,
                "ip_address": access.ip_address,
                "user_agent": access.user_agent,
                "typed_name": access.typed_name,
                "link_created_at": access.approval_link.created_at,
            }
            for access in access_page.object_list
        ]
        return {
            "approval": approval,
            "approval_history_page": links_page,
            "approval_access_page": access_page,
        }


class BriefingRedirectView(CapabilityRequiredMixin, View):
    """The old briefing address. The briefing is now the brand X-ray (D-78), so the link goes there."""

    required_capability = Capability.ACCESS_INTERNAL

    def get(self, request, *args, **kwargs):
        # Clients the person cannot see get 404, as before the redirect existed.
        client = get_object_or_404(visible_clients(request.membership), pk=kwargs["pk"])
        return redirect(f"{reverse('brand_xray')}?client={client.pk}")

    post = get


class BrandXrayView(CapabilityRequiredMixin, View):
    """The brand X-ray page (CLI-020 to CLI-024): a client selector, five cards and the action plan.

    Team members who can see the client see it; client people get 403 (CLI-023). Saving needs the
    briefing permission, checked by the service.
    """

    required_capability = Capability.ACCESS_INTERNAL
    template_name = "clients/brand_xray.html"

    def _selected(self):
        pk = self.request.GET.get("client") or self.request.POST.get("client")
        if not pk:
            return None
        clients = visible_clients(self.request.membership)
        try:
            return clients.get(pk=pk)
        except (Client.DoesNotExist, ValueError, ValidationError):
            # Another client, or an invalid id: the same answer as a client that does not exist.
            raise Http404("Client not found.") from None

    def get(self, request, *args, **kwargs):
        client = self._selected()
        if client is None:
            # Brand X-ray opens from a client's page only (Igor, 2026-12-28): without a client, go to the client list.
            return redirect("client_list")
        xray = brand_xray_of(client)
        cards = []
        for name in services.XRAY_CARD_FIELDS:
            cards.append({"name": name, "label": _CARD_LABELS[name], "value": getattr(xray, name, "") if xray else ""})
        items = list(xray.action_items.all()) if xray else []
        # UXC-45: the tasks of this client's action plan, the history of the work (only what the person can see).
        history = []
        if xray:
            history = list(visible_tasks(request.membership).filter(xray_item__xray=xray).order_by("due_date", "id"))
        return render(
            request,
            self.template_name,
            {
                "client": client,
                "breadcrumbs": crumbs((_("Clients"), reverse("client_list")), (_("Brand X-ray"), None)),
                "cards": cards,
                "items": items,
                "history": history,
                "can_edit": has_capability(request.membership, Capability.EDIT_BRIEFING),
            },
        )

    def post(self, request, *args, **kwargs):
        client = self._selected()
        if client is None:
            return redirect("client_list")
        fields = {name: request.POST.get(name, "") for name in services.XRAY_CARD_FIELDS}
        run_action(
            request,
            lambda: services.update_brand_xray(request.membership, client, **fields),
            success_message="Brand X-ray saved.",
        )
        return redirect(f"{reverse('brand_xray')}?client={client.pk}")


_CARD_LABELS = {
    "diagnosis": _("Diagnosis"),
    "persona": _("Persona"),
    "competition": _("Competition analysis"),
    "objective": _("Objective"),
    "tone_of_voice": _("Tone of voice"),
}


class XrayItemAddView(CapabilityRequiredMixin, View):
    required_capability = Capability.ACCESS_INTERNAL

    def post(self, request, *args, **kwargs):
        client = get_object_or_404(visible_clients(request.membership), pk=request.POST.get("client"))
        run_action(
            request,
            lambda: services.add_xray_action(request.membership, client, request.POST.get("text", "")),
            success_message="Action added.",
        )
        return redirect(f"{reverse('brand_xray')}?client={client.pk}")


class XrayItemCycleView(CapabilityRequiredMixin, View):
    required_capability = Capability.ACCESS_INTERNAL

    def post(self, request, *args, **kwargs):
        item = get_object_or_404(
            XrayActionItem.objects.select_related("xray__client"),
            pk=kwargs["pk"],
            organization=request.membership.organization,
        )
        run_action(request, lambda: services.cycle_xray_action(request.membership, item))
        return redirect(f"{reverse('brand_xray')}?client={item.xray.client_id}")


class XrayItemDeleteView(CapabilityRequiredMixin, View):
    required_capability = Capability.ACCESS_INTERNAL

    def post(self, request, *args, **kwargs):
        item = get_object_or_404(
            XrayActionItem.objects.select_related("xray__client"),
            pk=kwargs["pk"],
            organization=request.membership.organization,
        )
        client_id = item.xray.client_id
        run_action(
            request,
            lambda: services.delete_xray_action(request.membership, item),
            success_message="Action removed.",
        )
        return redirect(f"{reverse('brand_xray')}?client={client_id}")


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
        record = self.client_record
        breadcrumbs = crumbs(
            (_("Clients"), reverse("client_list")),
            (record.name, reverse("client_detail", args=[record.pk])),
            (_("New library link"), None),
        )
        return super().get_context_data(client_record=record, breadcrumbs=breadcrumbs, **kwargs)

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
    tab_label = ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["tab"] = self.tab
        context["can_admin"] = has_capability(self.request.membership, Capability.EDIT_CLIENT_ADMIN)
        # UXC-28: the trail goes back to the client, unless the view already set one (the General tab does).
        record = getattr(self, "client_record", None)
        if record is not None and "breadcrumbs" not in context:
            context["breadcrumbs"] = crumbs(
                (_("Clients"), reverse("client_list")),
                (record.name, reverse("client_detail", args=[record.pk])),
                (self.tab_label, None),
            )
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
            "country": self.client_record.country,
            "address": self.client_record.address,
            "postal_code": self.client_record.postal_code,
            "logo_url": self.client_record.logo_url,
            "client_approval_required": self.client_record.client_approval_required,
            "approval_mode": self.client_record.approval_mode,
            "approval_minimum": self.client_record.approval_minimum,
            "approval_without_login": self.client_record.approval_without_login,
            "link_expires": self.client_record.link_expires,
            "link_valid_days": self.client_record.link_valid_days,
        }

    def get_form_kwargs(self):
        # The most people in "a set number" is the number with access to this client (CLI-010).
        return {**super().get_form_kwargs(), "approver_count": approvers(self.client_record).count()}

    def get_context_data(self, **kwargs):
        breadcrumbs = crumbs(
            (_("Clients"), reverse("client_list")),
            (self.client_record.name, reverse("client_detail", args=[self.client_record.pk])),
            (_("Edit"), None),
        )
        return super().get_context_data(client=self.client_record, breadcrumbs=breadcrumbs, **kwargs)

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
    """The Social networks tab (CLI-016, CLI-027): the accounts of each network. Saved on its own."""

    tab = "networks"
    tab_label = _("Social networks")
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
        accounts = {}
        for row in ClientNetworkHandle.objects.filter(client=self.client_record, enabled=True):
            accounts.setdefault(row.network, []).append((str(row.pk), row.handle))
        return {**super().get_form_kwargs(), "networks": NETWORK_CHOICES, "accounts": accounts}

    def get_context_data(self, **kwargs):
        return super().get_context_data(client=self.client_record, **kwargs)

    def form_valid(self, form):
        saved = run_action(
            self.request,
            lambda: services.update_client_networks(
                self.request.membership, self.client_record, form.cleaned_data["accounts"]
            ),
            success_message="Client saved.",
        )
        if not saved:
            return self.form_invalid(form)
        return redirect("client_detail", pk=self.client_record.pk)


class ClientAdministrativeView(ClientTabsMixin, CapabilityRequiredMixin, FormView):
    """The Administrative tab (CLI-017): owner only, and it can restore an archived client."""

    tab = "admin"
    tab_label = _("Administrative")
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
        initial = {
            "plan": client.plan,
            "monthly_fee": client.monthly_fee,
            "starts_on": client.starts_on,
            "contract_months": client.contract_months,
            "due_day": client.due_day,
            "contract": client.contract,
            "admin_notes": client.admin_notes,
            "active": client.archived_at is None,
        }
        if client.monthly_fee is not None:
            initial["fee_currency"] = client.fee_currency
        return initial

    def get_form_kwargs(self):
        client = self.client_record
        current = client.fee_currency if client.monthly_fee is not None else None
        return {
            **super().get_form_kwargs(),
            "currencies": company_currencies(self.request.membership.organization, current),
            "saved_currency": client.fee_currency,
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
                fee_effective_month=data.get("fee_effective_month"),
                fee_on_inactive=data.get("fee_on_inactive") or None,
                **{name: data.get(name) for name in services.ADMIN_FIELDS},
            ),
            success_message="Client saved.",
        )
        if not saved:
            return self.form_invalid(form)
        self._report_hand_edited_fees(form)
        return redirect("client_detail", pk=self.client_record.pk)

    def _report_hand_edited_fees(self, form):
        """Tell the owner how many fee entries a fee change left as they were (FIN-017)."""
        month = form.cleaned_data.get("fee_effective_month")
        if month is None or not {"monthly_fee", "fee_currency", "due_day"} & set(form.changed_data):
            return
        left = client_fee.hand_edited_fee_entries(self.request.membership, self.client_record, month).count()
        if left:
            text = gettext("Fee entries edited by hand that kept their own values: %(count)d.")
            messages.info(self.request, text % {"count": left})
