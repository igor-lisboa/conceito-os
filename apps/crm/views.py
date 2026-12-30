import datetime

from django.contrib import messages
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.formats import date_format
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability, has_capability
from apps.ai.services import provider as ai_provider
from apps.core.breadcrumbs import crumbs
from apps.core.exceptions import DomainError
from apps.core.http import json_download, run_action, translated_message
from apps.core.pagination import LIST_PAGE_SIZE, paged

from . import drafts
from .anonymize import anonymize_lead
from .conversion import convert_lead
from .data_export import export_lead_data
from .forms import LeadForm, ProposalForm
from .models import Lead, LeadMove, LeadStage, Proposal, ProposalStatus
from .moves import move_lead
from .outcomes import OUTCOME_STAGES, month_leads, outcome_months, parse_month


class LeadBoardView(CapabilityRequiredMixin, ListView):
    """Leads grouped by stage, so the team sees the pipeline at a glance."""

    required_capability = Capability.MANAGE_CRM
    template_name = "crm/lead_board.html"
    context_object_name = "leads"

    def get_queryset(self):
        return Lead.objects.filter(organization=self.request.membership.organization)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        queryset = Lead.objects.filter(organization=self.request.membership.organization).select_related(
            "owner__user"
        ).order_by("-updated_at", "-id")
        # Each column reads its own leads and pages through them (Igor, 2026-12-28): a big pipeline stays usable.
        # The stage names are English in the domain; the web edge translates them (gettext) for the page.
        context["columns"] = []
        for stage in LeadStage:
            column = {"stage": stage, "title": gettext(stage.label), "months": None}
            if stage.value in OUTCOME_STAGES:
                # Contract signed and Declined hold months, not cards: a month's leads load when it is opened (D-165).
                column["months"] = [
                    {
                        "label": date_format(month, "F Y"),
                        "url": reverse("lead_outcome_month", args=[stage.value, month.strftime("%Y-%m")]),
                    }
                    for month in outcome_months(self.request.membership.organization, stage.value)
                ]
            else:
                column_leads = queryset.filter(stage=stage.value)
                column["leads"] = paged(self.request, column_leads, f"{stage.value}_page", LIST_PAGE_SIZE)
                column["total"] = column_leads.count()
            context["columns"].append(column)
        context["stage_choices"] = [(value, gettext(label)) for value, label in LeadStage.choices()]
        context["can_convert"] = has_capability(self.request.membership, Capability.CREATE_CLIENT)
        return context


class LeadCreateView(CapabilityRequiredMixin, CreateView):
    required_capability = Capability.MANAGE_CRM
    template_name = "crm/lead_form.html"
    form_class = LeadForm
    success_url = reverse_lazy("lead_board")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["breadcrumbs"] = crumbs((_("CRM"), reverse("lead_board")), (_("New lead"), None))
        return context

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["membership"] = self.request.membership
        return kwargs

    def form_valid(self, form):
        form.instance.organization = self.request.membership.organization
        messages.success(self.request, gettext("Lead saved."))
        return super().form_valid(form)


class LeadDetailView(CapabilityRequiredMixin, DetailView):
    """One lead's data, with its stage and (until anonymized) the actions to change it."""

    required_capability = Capability.MANAGE_CRM
    template_name = "crm/lead_detail.html"
    context_object_name = "lead"

    def get_queryset(self):
        return Lead.objects.filter(organization=self.request.membership.organization)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["stage_choices"] = [(value, gettext(label)) for value, label in LeadStage.choices()]
        context["moves"] = self.object.moves.select_related("moved_by")
        # UXC-15: the open tasks of this lead, with their dates (the lead page is for CRM people only).
        context["open_tasks"] = self.object.tasks.filter(done_at__isnull=True, canceled_at__isnull=True).order_by(
            "due_date", "id"
        )
        context["can_convert"] = has_capability(self.request.membership, Capability.CREATE_CLIENT)
        context["ai_provider"] = ai_provider()
        context["drafts"] = self.object.drafts.select_related("approved_by") if context["ai_provider"] else []
        context["breadcrumbs"] = crumbs((_("CRM"), reverse("lead_board")), (self.object.name, None))
        return context


class LeadConvertView(CapabilityRequiredMixin, View):
    """Create a client from a lead in the Contract signed column, and start its onboarding (CRM-008)."""

    required_capability = Capability.MANAGE_CRM

    def post(self, request, pk):
        membership = request.membership
        lead = Lead.objects.filter(organization=membership.organization, pk=pk).first()
        if lead is None:
            raise Http404("Not found.")
        result = {}

        def action():
            result["client"] = convert_lead(membership, lead)

        if run_action(request, action, "Client created from the lead."):
            return redirect(reverse("client_detail", args=[result["client"].pk]))
        return redirect(reverse("lead_detail", args=[lead.pk]))


class LeadUpdateView(CapabilityRequiredMixin, UpdateView):
    """Edit a lead. An anonymized lead is read-only: its personal data is gone for good."""

    required_capability = Capability.MANAGE_CRM
    template_name = "crm/lead_form.html"
    form_class = LeadForm

    def get_queryset(self):
        return Lead.objects.filter(organization=self.request.membership.organization)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["membership"] = self.request.membership
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["breadcrumbs"] = crumbs(
            (_("CRM"), reverse("lead_board")),
            (self.object.name, reverse("lead_detail", args=[self.object.pk])),
            (_("Edit"), None),
        )
        return context

    def get(self, request, *args, **kwargs):
        if self.get_object().is_anonymized:
            messages.error(request, gettext("An anonymized lead cannot be changed."))
            return redirect("lead_detail", pk=self.get_object().pk)
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        if self.get_object().is_anonymized:
            messages.error(request, gettext("An anonymized lead cannot be changed."))
            return redirect("lead_detail", pk=self.get_object().pk)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        previous = form.initial.get("stage")
        response = super().form_valid(form)
        if previous and previous != self.object.stage:
            # A stage change made in the form is a move too (CRM-016).
            LeadMove.objects.create(
                organization_id=self.object.organization_id,
                lead=self.object,
                from_stage=previous,
                to_stage=self.object.stage,
                moved_by=self.request.user,
            )
        messages.success(self.request, gettext("Lead saved."))
        return response

    def get_success_url(self):
        return reverse("lead_detail", args=[self.object.pk])


class LeadDraftView(CapabilityRequiredMixin, View):
    """The AI draft of the first message to a lead: ask, change, approve, discard (CRM-020)."""

    required_capability = Capability.MANAGE_CRM
    http_method_names = ["post"]

    def post(self, request, pk):
        if ai_provider() is None:
            raise Http404("The AI drafts are turned off.")
        membership, text = request.membership, request.POST.get("text", "")
        actions = {
            "write": (lambda: drafts.generate(membership, pk), "Draft written. Read it before you use it."),
            "save": (lambda: drafts.save(membership, pk, text), "Draft saved."),
            "approve": (lambda: drafts.approve(membership, pk, text), "Message approved. Copy it to send it yourself."),
            "discard": (lambda: drafts.discard(membership, pk), "Draft discarded."),
        }
        if request.POST.get("action") not in actions:
            raise Http404("Unknown action.")
        action, done = actions[request.POST["action"]]
        run_action(request, action, done)
        return redirect(reverse("lead_detail", args=[pk]) + "#draft")


class LeadAnonymizeView(CapabilityRequiredMixin, View):
    """Owner or CRM person action: anonymize a lead's personal data on request (D-17)."""

    required_capability = Capability.MANAGE_CRM
    http_method_names = ["post"]

    def post(self, request, pk):
        lead = get_object_or_404(Lead, pk=pk, organization=request.membership.organization)
        run_action(
            request,
            lambda: anonymize_lead(request.membership, lead),
            success_message="Lead anonymized.",
        )
        return redirect("lead_board")


class LeadDataExportView(CapabilityRequiredMixin, View):
    """A copy of one lead's data, to answer that person's request (SEC-009, D-101). POST: it is audited."""

    required_capability = Capability.MANAGE_CRM
    http_method_names = ["post"]

    def post(self, request, pk):
        lead = get_object_or_404(Lead, pk=pk, organization=request.membership.organization)
        return json_download(export_lead_data(request.membership, lead), "lead-data.json")


class LeadStageView(CapabilityRequiredMixin, View):
    """Move a lead to another column (CRM-015, CRM-016). The board's drag sends JSON; the form works without it."""

    required_capability = Capability.MANAGE_CRM
    http_method_names = ["post"]

    def post(self, request, pk):
        lead = get_object_or_404(Lead, pk=pk, organization=request.membership.organization)
        stage = request.POST.get("stage", "")
        wants_json = request.headers.get("X-Requested-With") == "fetch"
        try:
            move_lead(request.membership, lead, stage, request.POST.get("reason", ""))
        except DomainError as error:
            if wants_json:
                return JsonResponse({"ok": False, "message": translated_message(error)}, status=400)
            messages.error(request, translated_message(error))
            # The lead's page has the field for the reason; the card has only the list of stages.
            return redirect("lead_detail", pk=lead.pk) if stage == LeadStage.DECLINED.value else redirect("lead_board")
        if wants_json:
            return JsonResponse({"ok": True, "stage": lead.stage, "message": gettext("Lead moved.")})
        messages.success(request, gettext("Stage updated."))
        return redirect("lead_board")


class LeadOutcomeMonthView(CapabilityRequiredMixin, View):
    """The leads that reached one outcome in one month. A fetch gets the cards only; a page gets the page."""

    required_capability = Capability.MANAGE_CRM
    http_method_names = ["get"]

    def get(self, request, stage, month):
        parsed = parse_month(month)
        if parsed is None or stage not in OUTCOME_STAGES:
            raise Http404("Month not found.")
        year, number = parsed
        context = {
            "leads": month_leads(request.membership.organization, stage, year, number),
            "label": date_format(datetime.date(year, number, 1), "F Y"),
            "stage_title": gettext(LeadStage(stage).label),
            "stage_choices": [(value, gettext(label)) for value, label in LeadStage.choices()],
            "can_convert": has_capability(request.membership, Capability.CREATE_CLIENT),
        }
        if request.headers.get("X-Requested-With") == "fetch":
            return render(request, "crm/_outcome_list.html", context)
        context["breadcrumbs"] = crumbs((_("CRM"), reverse("lead_board")), (context["label"], None))
        return render(request, "crm/outcome_month.html", context)


class ProposalListView(CapabilityRequiredMixin, ListView):
    required_capability = Capability.MANAGE_CRM
    template_name = "crm/proposal_list.html"
    context_object_name = "proposals"
    paginate_by = LIST_PAGE_SIZE

    def get_queryset(self):
        return Proposal.objects.filter(organization=self.request.membership.organization).select_related(
            "lead", "client"
        ).order_by("-updated_at", "-id")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["status_choices"] = [(value, gettext(label)) for value, label in ProposalStatus.choices()]
        return context


class ProposalCreateView(CapabilityRequiredMixin, CreateView):
    required_capability = Capability.MANAGE_CRM
    template_name = "crm/proposal_form.html"
    form_class = ProposalForm
    success_url = reverse_lazy("proposal_list")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["breadcrumbs"] = crumbs(
            (_("CRM"), reverse("lead_board")),
            (_("Proposals"), reverse("proposal_list")),
            (_("New proposal"), None),
        )
        return context

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["membership"] = self.request.membership
        return kwargs

    def form_valid(self, form):
        form.instance.organization = self.request.membership.organization
        messages.success(self.request, gettext("Proposal saved."))
        return super().form_valid(form)


class ProposalStatusView(CapabilityRequiredMixin, View):
    required_capability = Capability.MANAGE_CRM
    http_method_names = ["post"]

    def post(self, request, pk):
        proposal = get_object_or_404(Proposal, pk=pk, organization=request.membership.organization)
        status = request.POST.get("status", "")
        if status not in ProposalStatus.values():
            messages.error(request, gettext("Unknown status."))
        else:
            proposal.status = status
            proposal.save(update_fields=["status", "updated_at"])
            messages.success(request, gettext("Status updated."))
        return redirect("proposal_list")
