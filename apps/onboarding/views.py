"""The Onboarding page and its actions (DLV-062; ONB-011 to ONB-017).

Views only read the request and call the services; the rules are in services.py. Lookups go through the
visible scope, so another client's or organization's ids answer 404.
"""

from uuid import UUID

from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import TemplateView

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability, has_capability
from apps.accounts.roles import Role
from apps.clients.queries import visible_clients
from apps.core.breadcrumbs import crumbs
from apps.core.exceptions import NotFound
from apps.core.http import run_action

from . import briefing, services, standard_steps
from .models import ChecklistKind


def _visible_client_or_404(membership, raw_pk):
    try:
        pk = UUID(str(raw_pk))
    except ValueError:
        raise Http404("Not found.") from None
    client = visible_clients(membership).filter(pk=pk).first()
    if client is None:
        raise Http404("Not found.")
    return client


def _page_url(client_pk, kind):
    return f"{reverse('onboarding')}?client={client_pk}&kind={kind}"


class OnboardingView(CapabilityRequiredMixin, TemplateView):
    """One page: a client selector, the Onboarding/Offboarding toggle and the checklist (ONB-011)."""

    required_capability = Capability.ACCESS_INTERNAL
    template_name = "onboarding/onboarding.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = self.request.membership
        kind = self.request.GET.get("kind", ChecklistKind.ONBOARDING.value)
        if kind not in ChecklistKind.values():
            kind = ChecklistKind.ONBOARDING.value
        show_hidden = self.request.GET.get("show_hidden") == "1"
        client = None
        if self.request.GET.get("client"):
            client = _visible_client_or_404(membership, self.request.GET["client"])

        context.update({
            "clients": visible_clients(membership).order_by("name"),
            "kind": kind,
            "kinds": ChecklistKind,
            "client": client,
            "show_hidden": show_hidden,
            "can_manage": client is not None and services.can_manage(membership, client),
            "can_start_offboarding": membership.role == Role.OWNER,
            "can_edit_standard": has_capability(membership, Capability.EDIT_STANDARD_STEPS),
        })
        if client is not None:
            checklist = services.checklist_for(membership, client, kind)
            context["checklist"] = checklist
            if checklist is not None:
                context.update(services.checklist_view(checklist, show_hidden=show_hidden))
        return context


class ChecklistStartView(CapabilityRequiredMixin, View):
    required_capability = Capability.ACCESS_INTERNAL

    def post(self, request):
        membership = request.membership
        client = _visible_client_or_404(membership, request.POST.get("client"))
        kind = request.POST.get("kind")
        if kind not in ChecklistKind.values():
            raise Http404("Not found.")
        run_action(request, lambda: services.start_checklist(membership, client, kind), "Checklist started.")
        return redirect(_page_url(client.pk, kind))


class _ChecklistAction(CapabilityRequiredMixin, View):
    """A POST on one checklist. Subclasses say how to find it and what to do."""

    required_capability = Capability.ACCESS_INTERNAL
    success_message = None

    def locate(self, membership, pk):
        raise NotImplementedError

    def act(self, membership, request, pk):
        raise NotImplementedError

    def post(self, request, pk):
        membership = request.membership
        try:
            checklist = self.locate(membership, pk)
        except NotFound:
            raise Http404("Not found.") from None
        run_action(request, lambda: self.act(membership, request, pk), self.success_message)
        return redirect(_page_url(checklist.client_id, checklist.kind))


class _StepAction(_ChecklistAction):
    def locate(self, membership, pk):
        return services.scoped_step(membership, pk).checklist


class StepTickView(_StepAction):
    def act(self, membership, request, pk):
        services.tick_step(membership, pk, done=request.POST.get("done") == "1")


class StepNoteView(_StepAction):
    success_message = "Note saved."

    def act(self, membership, request, pk):
        services.save_note(membership, pk, request.POST.get("note", ""))


class StepHideView(_StepAction):
    def act(self, membership, request, pk):
        hidden = request.POST.get("hidden") == "1"
        services.set_hidden(membership, pk, hidden=hidden)

    def post(self, request, pk):
        self.success_message = "Step hidden." if request.POST.get("hidden") == "1" else "Step shown."
        return super().post(request, pk)


class StepDeleteView(_StepAction):
    success_message = "Step deleted."

    def act(self, membership, request, pk):
        services.delete_step(membership, pk)


class StepAddView(_ChecklistAction):
    success_message = "Step added."

    def locate(self, membership, pk):
        return services.scoped_checklist(membership, pk)

    def act(self, membership, request, pk):
        services.add_step(membership, pk, request.POST.get("area", ""), request.POST.get("title", ""))


def _kind_or_404(value):
    if value not in ChecklistKind.values():
        raise Http404("Not found.")
    return value


class StandardStepsView(CapabilityRequiredMixin, TemplateView):
    """The list every new checklist starts from. Owner only (ONB-019)."""

    required_capability = Capability.EDIT_STANDARD_STEPS
    template_name = "onboarding/standard_steps.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        kind = _kind_or_404(self.request.GET.get("kind", ChecklistKind.ONBOARDING.value))
        context.update({
            "kind": kind,
            "areas": standard_steps.areas_for_editing(self.request.membership, kind),
            "breadcrumbs": crumbs((_("Onboarding"), reverse("onboarding")), (_("Standard steps"), None)),
        })
        return context


class StandardStepsChangeView(CapabilityRequiredMixin, View):
    """One POST per change; the service checks the rules and the owner's capability."""

    required_capability = Capability.EDIT_STANDARD_STEPS
    http_method_names = ["post"]

    def post(self, request):
        kind = _kind_or_404(request.POST.get("kind"))
        membership, title = request.membership, request.POST.get("title", "")
        action = request.POST.get("action")
        if action in ("rename", "up", "down", "remove"):
            try:
                step = UUID(request.POST.get("step", ""))
            except ValueError:
                raise Http404("Not found.") from None
        calls = {
            "add": lambda: standard_steps.add(membership, kind, request.POST.get("area"), title),
            "rename": lambda: standard_steps.rename(membership, step, title),
            "up": lambda: standard_steps.move(membership, step, up=True),
            "down": lambda: standard_steps.move(membership, step, up=False),
            "remove": lambda: standard_steps.remove(membership, step),
            "restore": lambda: standard_steps.restore(membership, kind),
        }
        if action not in calls:
            raise Http404("Not found.")
        run_action(request, calls[action], "Standard steps updated.")
        return redirect(f"{reverse('onboarding_standard')}?kind={kind}")


class ClientAnswersView(CapabilityRequiredMixin, TemplateView):
    """What the client answered in the portal, and every version before (ONB-020). Only what was sent."""

    required_capability = Capability.ACCESS_INTERNAL
    template_name = "onboarding/client_answers.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        client = _visible_client_or_404(self.request.membership, self.kwargs["pk"])
        versions = list(briefing.versions_for_team(self.request.membership, client))
        asked = self.request.GET.get("version")
        shown = versions[0] if versions else None
        if asked:
            shown = next((version for version in versions if str(version.number) == asked), None)
            if shown is None:
                raise Http404("Not found.")
        context.update({
            "client": client,
            "versions": versions,
            "shown": shown,
            "sections": briefing.answers_to_read(shown.answers) if shown else [],
            "breadcrumbs": crumbs(
                (_("Clients"), reverse("client_list")),
                (client.name, reverse("client_detail", args=[client.pk])),
                (_("Client's briefing"), None),
            ),
        })
        return context
