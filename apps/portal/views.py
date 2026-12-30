"""Client portal: a client sees and decides on their own content, nothing internal.

The portal reuses the same service as the internal app, so a client can only do
what the content lifecycle allows (approve or request changes while the piece
is in client review).
"""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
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
from apps.production.comments import add_chat_message, chat_messages, delete_comment, mark_post_messages, update_comment
from apps.production.composition import build_content_service
from apps.production.domain.content import ApprovalStage
from apps.production.models import Approval, Comment, CommentKind
from apps.production.post_views import record_views
from apps.production.queries import (
    CLIENT_READS,
    client_approval_progress,
    client_posts,
    recorded_by_team,
    title_for_client,
    version_for_client,
)

from . import review
from .forms import ClientDecisionForm
from .general_chat import (
    add_general_message,
    client_chats_for,
    delete_general_message,
    general_messages,
    mark_general_messages,
    update_general_message,
)
from .models import ClientChatMessage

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
        viewer=request.user,
        undo_user_id=membership.user_id,
        page_number=params.get("page", 1),
    )
    context = {"page": page, "organization": membership.organization, "link_token": None}
    return render(request, REVIEW_TEMPLATE, context, status=status)


class PortalListView(CapabilityRequiredMixin, View):
    """The review page: posts waiting for approval, and the approved ones (DLV-042, POR-013)."""

    required_capability = Capability.ACCESS_PORTAL

    def get(self, request, *args, **kwargs):
        return _review_response(request)


def _chat_client(request, pk):
    """The client whose general chat this signed-in person may use; any other is "not found" (SEC-017)."""
    clients = client_chats_for(actor_for(request.membership), request.membership.organization)
    return get_object_or_404(clients, pk=pk)


class PortalGeneralCommentView(CapabilityRequiredMixin, View):
    """A message in a client's general chat (POR-024, DLV-045). Only the clients this person can see."""

    required_capability = Capability.ACCESS_PORTAL
    http_method_names = ["post"]

    def post(self, request, pk):
        client = _chat_client(request, pk)
        body = request.POST.get("body", "").strip()
        if not body or len(body) > 2000:
            messages.error(request, gettext("Write a comment of up to 2000 characters."))
        else:
            add_general_message(client, body, author=request.user)
            messages.success(request, gettext("Message sent."))
        return redirect("portal_list")


class PortalGeneralChatThreadView(CapabilityRequiredMixin, View):
    """A client's general chat as a fragment, read every few seconds (DLV-046, POR-026)."""

    required_capability = Capability.ACCESS_PORTAL
    http_method_names = ["get"]

    def get(self, request, pk):
        client = _chat_client(request, pk)
        thread = mark_general_messages(general_messages(client), request.user, "portal")
        return render(request, "components/chat_thread.html", {"thread_messages": thread})


def _own_general_message(request, pk, message_pk):
    client = _chat_client(request, pk)
    message = get_object_or_404(ClientChatMessage, pk=message_pk, client=client)
    if message.author_id != request.user.pk:
        raise PermissionDenied
    return message


class PortalGeneralEditView(CapabilityRequiredMixin, View):
    """The author edits their own general-chat message (POR-024). POST only."""

    required_capability = Capability.ACCESS_PORTAL
    http_method_names = ["post"]

    def post(self, request, pk, message_pk):
        message = _own_general_message(request, pk, message_pk)
        body = request.POST.get("body", "").strip()
        if not body or len(body) > 2000:
            messages.error(request, gettext("Write a comment of up to 2000 characters."))
        else:
            run_action(request, lambda: update_general_message(message, body), "Message updated.")
        return redirect("portal_list")


class PortalGeneralDeleteView(CapabilityRequiredMixin, View):
    """The author removes their own general-chat message (POR-024). POST only."""

    required_capability = Capability.ACCESS_PORTAL
    http_method_names = ["post"]

    def post(self, request, pk, message_pk):
        delete_general_message(_own_general_message(request, pk, message_pk))
        messages.success(request, gettext("Comment removed."))
        return redirect("portal_list")


def _own_post_message(request, pk, comment_pk):
    content = get_object_or_404(client_posts(actor_for(request.membership)), pk=pk)
    comment = get_object_or_404(Comment, pk=comment_pk, content=content, kind=CommentKind.CHAT)
    if comment.author_id != request.user.pk:
        raise PermissionDenied
    return content, comment


class PortalChatEditView(CapabilityRequiredMixin, View):
    """The author edits their own post-chat message on the portal (POR-024). POST only."""

    required_capability = Capability.ACCESS_PORTAL
    http_method_names = ["post"]

    def post(self, request, pk, comment_pk):
        content, comment = _own_post_message(request, pk, comment_pk)
        body = request.POST.get("body", "").strip()
        if not body or len(body) > 2000:
            messages.error(request, gettext("Write a comment of up to 2000 characters."))
        else:
            run_action(request, lambda: update_comment(comment, body), "Message updated.")
        return redirect("portal_detail", pk=content.pk)


class PortalChatDeleteView(CapabilityRequiredMixin, View):
    """The author removes their own post-chat message on the portal (POR-024). POST only."""

    required_capability = Capability.ACCESS_PORTAL
    http_method_names = ["post"]

    def post(self, request, pk, comment_pk):
        content, comment = _own_post_message(request, pk, comment_pk)
        delete_comment(comment)
        messages.success(request, gettext("Comment removed."))
        return redirect("portal_detail", pk=content.pk)


class PortalReviewDecisionView(CapabilityRequiredMixin, View):
    """A decision from the review page. A refused one shows the page again with what was typed (POR-028)."""

    required_capability = Capability.ACCESS_PORTAL
    http_method_names = ["post"]

    def post(self, request, pk):
        content = get_object_or_404(client_posts(actor_for(request.membership)), pk=pk)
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
        if approve:
            messages.info(request, gettext("You can undo your approval for 2 minutes after you gave it."))
        return redirect("portal_list")


class PortalSeenView(CapabilityRequiredMixin, View):
    """The review page says which posts stayed on the screen, for the team's "who saw" (POR-027)."""

    required_capability = Capability.ACCESS_PORTAL
    http_method_names = ["post"]

    def post(self, request):
        record_views(actor_for(request.membership), request.POST.getlist("post"))
        return HttpResponse(status=204)


class PortalReviewUndoView(CapabilityRequiredMixin, View):
    """Undo the signed-in person's own approval within the undo time (D-126)."""

    required_capability = Capability.ACCESS_PORTAL
    http_method_names = ["post"]

    def post(self, request, pk):
        content = get_object_or_404(client_posts(actor_for(request.membership)), pk=pk)
        try:
            review.undo(actor_for(request.membership), content.pk)
        except DomainError as error:
            messages.error(request, translated_message(error))
            return redirect("portal_list")
        messages.success(request, gettext("Your approval was undone. The post is waiting for your decision again."))
        return redirect("portal_list")


class PortalDetailView(CapabilityRequiredMixin, DetailView):
    required_capability = Capability.ACCESS_PORTAL
    template_name = "portal/detail.html"

    def get_queryset(self):
        return client_posts(actor_for(self.request.membership)).select_related("client")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Never a version the team is still working on (POR-029).
        context["latest"] = version_for_client(self.object)
        context["being_reworked"] = self.object.state not in CLIENT_READS
        context["client_title"] = title_for_client(self.object)
        if not context["being_reworked"]:  # the date may change while the team works on the post
            context["client_date"] = self.object.scheduled_for or self.object.planned_for
        # Only the client-stage history. Internal comments never reach the portal.
        # What the team wrote when it recorded or removed a decision is an internal reason, so the page says only
        # that the agency recorded it (POR-029, PRO-050).
        context["client_approvals"] = Approval.objects.filter(
            content=self.object, stage=ApprovalStage.CLIENT.value
        ).select_related("version").annotate(by_team=recorded_by_team())
        self.object.client_state = review.client_state(self.object)
        self.object.undo_available = review.undo_available(self.object, self.request.user.pk)
        self.object.approved_by_me = review.approved_by(self.object, self.request.user.pk)
        # Opening the post is recorded for the team's "who saw" (POR-027). It is not an approval.
        if not context["being_reworked"]:
            build_content_service().record_view(actor_for(self.request.membership), self.object.pk)
        context["approval_progress"] = client_approval_progress(self.object, self.request.user.pk)
        # The post chat only. Internal notes never reach the portal (D-63, POR-024).
        context["chat_messages"] = mark_post_messages(chat_messages(self.object), self.request.user, self.object)
        return context

    def post(self, request, *args, **kwargs):
        content = self.get_object()
        form = ClientDecisionForm(request.POST)
        if not form.is_valid():
            return self._refused(content, gettext("Choose approve or request changes."))

        approve = form.cleaned_data["decision"] == ClientDecisionForm.APPROVE
        try:
            review.decide(
                actor_for(request.membership), content.pk, approve=approve, comment=form.cleaned_data["comment"],
                author=request.user,
            )
        except DomainError as error:
            return self._refused(content, translated_message(error))
        messages.success(request, gettext("Thank you! Your decision was recorded."))
        return redirect("portal_detail", pk=content.pk)

    def _refused(self, content, message):
        """The same page again, with the reason and what was typed (POR-028)."""
        self.object = content
        failed = {"id": str(content.pk), "comment": self.request.POST.get("comment", ""), "message": message}
        return self.render_to_response(self.get_context_data(object=content, failed=failed), status=400)


class PortalCommentView(CapabilityRequiredMixin, View):
    """A client's message in the post chat (POR-024). Visible to the team and to the client."""

    required_capability = Capability.ACCESS_PORTAL
    http_method_names = ["post"]

    def post(self, request, pk):
        content = get_object_or_404(client_posts(actor_for(request.membership)), pk=pk)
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
        content = get_object_or_404(client_posts(actor_for(request.membership)), pk=pk)
        thread = mark_post_messages(chat_messages(content), request.user, content)
        return render(request, "components/chat_thread.html", {"thread_messages": thread})


class PortalApprovalProgressView(CapabilityRequiredMixin, View):
    """The client's approval progress as a fragment, read by the browser while the post waits (DLV-046).

    Read-only: the decision form stays on the page, outside the polled part.
    """

    required_capability = Capability.ACCESS_PORTAL
    http_method_names = ["get"]

    def get(self, request, pk):
        content = get_object_or_404(client_posts(actor_for(request.membership)), pk=pk)
        progress = client_approval_progress(content, request.user.pk) if content.state == "client_review" else None
        return render(request, "portal/_approval_progress.html", {"approval_progress": progress})
