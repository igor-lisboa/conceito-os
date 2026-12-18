"""Client portal: a client sees and decides on their own content, nothing internal.

The portal reuses the same service as the internal app, so a client can only do
what the content lifecycle allows (approve or request changes while the piece
is in client review).
"""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext
from django.views import View
from django.views.generic import DetailView

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability
from apps.core.actors import actor_for
from apps.core.exceptions import DomainError
from apps.core.http import run_action, translated_message
from apps.production.comments import add_chat_message, chat_messages
from apps.production.composition import build_content_service
from apps.production.domain.content import ApprovalStage
from apps.production.models import Approval
from apps.production.queries import client_approval_progress, visible_content

from . import review
from .forms import ClientDecisionForm

REVIEW_TEMPLATE = "portal/review.html"


def _review_response(request, *, failed=None, status=200, tab=None, view=None, network=None):
    """The review page for a signed-in client person (POR-013). `failed` keeps a refused decision's text."""
    membership = request.membership
    params = request.GET
    page = review.review_page(
        actor_for(membership),
        membership.organization,
        tab=tab or params.get("tab", review.TAB_WAITING),
        view=view or params.get("view", review.VIEW_LIST),
        network=network if network is not None else params.get("network", ""),
        failed=failed,
    )
    context = {"page": page, "organization": membership.organization, "link_token": None}
    return render(request, REVIEW_TEMPLATE, context, status=status)


class PortalListView(CapabilityRequiredMixin, View):
    """The review page: posts waiting for approval, and the approved ones (DLV-042, POR-013)."""

    required_capability = Capability.ACCESS_PORTAL

    def get(self, request, *args, **kwargs):
        return _review_response(request)


class PortalReviewDecisionView(CapabilityRequiredMixin, View):
    """A decision from the review page. A refused one shows the page again with what was typed (POR-028)."""

    required_capability = Capability.ACCESS_PORTAL
    http_method_names = ["post"]

    def post(self, request, pk):
        content = get_object_or_404(visible_content(actor_for(request.membership)), pk=pk)
        form = ClientDecisionForm(request.POST)
        comment = request.POST.get("comment", "")
        if not form.is_valid():
            failed = {"id": str(pk), "comment": comment, "message": gettext("Choose approve or request changes.")}
            return _review_response(request, failed=failed, status=400)
        approve = form.cleaned_data["decision"] == ClientDecisionForm.APPROVE
        try:
            review.decide(
                actor_for(request.membership), content.pk, approve=approve, comment=comment, author=request.user,
            )
        except DomainError as error:
            failed = {"id": str(pk), "comment": comment, "message": translated_message(error)}
            return _review_response(request, failed=failed, status=400)
        messages.success(request, gettext("Thank you! Your decision was recorded."))
        return redirect("portal_list")


class PortalDetailView(CapabilityRequiredMixin, DetailView):
    required_capability = Capability.ACCESS_PORTAL
    template_name = "portal/detail.html"

    def get_queryset(self):
        return visible_content(actor_for(self.request.membership)).select_related("client")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["latest"] = self.object.versions.order_by("-number").first()
        # Only the client-stage history. Internal comments never reach the portal.
        context["client_approvals"] = Approval.objects.filter(
            content=self.object, stage=ApprovalStage.CLIENT.value
        ).select_related("version")
        context["decision_form"] = ClientDecisionForm()
        # Opening the post is recorded for the team's "who saw" (POR-027). It is not an approval.
        build_content_service().record_view(actor_for(self.request.membership), self.object.pk)
        context["approval_progress"] = client_approval_progress(self.object, self.request.user.pk)
        # The post chat only. Internal notes never reach the portal (D-63, POR-024).
        context["chat_messages"] = chat_messages(self.object)
        return context

    def post(self, request, *args, **kwargs):
        content = self.get_object()
        form = ClientDecisionForm(request.POST)
        if not form.is_valid():
            messages.error(request, gettext("Choose approve or request changes."))
            return redirect("portal_detail", pk=content.pk)

        approve = form.cleaned_data["decision"] == ClientDecisionForm.APPROVE
        run_action(
            request,
            lambda: review.decide(
                actor_for(request.membership),
                content.pk,
                approve=approve,
                comment=form.cleaned_data["comment"],
                author=request.user,
            ),
            success_message="Thank you! Your decision was recorded.",
        )
        return redirect("portal_detail", pk=content.pk)


class PortalCommentView(CapabilityRequiredMixin, View):
    """A client's message in the post chat (POR-024). Visible to the team and to the client."""

    required_capability = Capability.ACCESS_PORTAL
    http_method_names = ["post"]

    def post(self, request, pk):
        content = get_object_or_404(visible_content(actor_for(request.membership)), pk=pk)
        body = request.POST.get("body", "").strip()
        if not body or len(body) > 2000:
            messages.error(request, gettext("Write a comment of up to 2000 characters."))
        else:
            add_chat_message(content, body, author=request.user)
            messages.success(request, gettext("Comment sent."))
        # The review page sends "next" so the person stays on the list they were reading.
        next_url = request.POST.get("next", "")
        if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            return redirect(next_url)
        return redirect("portal_detail", pk=pk)


class PortalChatThreadView(CapabilityRequiredMixin, View):
    """The post chat as a fragment, read every few seconds by the browser (DLV-046, POR-026)."""

    required_capability = Capability.ACCESS_PORTAL
    http_method_names = ["get"]

    def get(self, request, pk):
        content = get_object_or_404(visible_content(actor_for(request.membership)), pk=pk)
        return render(request, "components/chat_thread.html", {"thread_messages": chat_messages(content)})
