"""Web layer for internal users. Views translate HTTP into service calls and back.

They hold no business rules: they read the form, call ContentService, and show
the result. Errors are translated by core/http.py.
"""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext
from django.views import View
from django.views.generic import DetailView, FormView, ListView

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability, has_capability
from apps.core.actors import actor_for
from apps.core.http import run_action

from .comments import add_comment, can_change_comment, delete_comment, update_comment
from .composition import build_content_service
from .domain.content import VersionData
from .domain.states import ContentState
from .forms import (
    ContentActionForm,
    ContentForm,
    ContentListFilterForm,
    ContentVersionForm,
    PlannedDateForm,
    with_client_approval,
)
from .models import ContentItem
from .queries import client_approval_progress, visible_content


def _available_actions(actor, state):
    """Which buttons to show. A convenience only: the service enforces the same rules."""
    can_edit = has_capability(actor, Capability.EDIT_CONTENT)
    can_approve = has_capability(actor, Capability.APPROVE_INTERNAL)
    can_schedule = has_capability(actor, Capability.SCHEDULE_CONTENT)
    return {
        "plan": can_edit and state == ContentState.DRAFT,
        "start_production": can_edit and state in (ContentState.PLANNED, ContentState.CHANGES_REQUESTED),
        "send_internal_review": can_edit and state == ContentState.IN_PRODUCTION,
        "approve_internal": can_approve and state == ContentState.INTERNAL_REVIEW,
        "reject_internal": can_approve and state == ContentState.INTERNAL_REVIEW,
        "schedule": can_schedule and state in (ContentState.APPROVED, ContentState.FAILED),
        "unschedule": can_schedule and state == ContentState.SCHEDULED,
        "mark_published": can_schedule and state == ContentState.SCHEDULED,
        "mark_failed": can_schedule and state == ContentState.SCHEDULED,
        "reschedule": can_edit and state not in (ContentState.SCHEDULED, ContentState.PUBLISHED),
        "undo_publish": can_schedule and state == ContentState.PUBLISHED,
    }


class ContentListView(CapabilityRequiredMixin, ListView):
    required_capability = Capability.ACCESS_INTERNAL
    template_name = "production/content_list.html"
    context_object_name = "items"

    def get_queryset(self):
        self.filter_form = ContentListFilterForm(self.request.GET or None, membership=self.request.membership)
        queryset = with_client_approval(
            visible_content(actor_for(self.request.membership)).select_related("client")
        )
        return self.filter_form.apply(queryset)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = self.filter_form
        return context


class ContentCreateView(CapabilityRequiredMixin, FormView):
    required_capability = Capability.CREATE_CONTENT
    template_name = "production/content_form.html"
    form_class = ContentForm
    success_url = reverse_lazy("content_list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["membership"] = self.request.membership
        return kwargs

    def form_valid(self, form):
        data = form.cleaned_data
        owner = data["owner"]
        created = run_action(
            self.request,
            lambda: build_content_service().create(
                actor_for(self.request.membership),
                client_id=data["client"].pk,
                title=data["title"],
                channel=data["channel"],
                content_format=data["content_format"],
                owner_id=owner.pk if owner else None,
                campaign_id=data["campaign"].pk if data.get("campaign") else None,
                version=VersionData(
                    caption=data["caption"],
                    cta=data["cta"],
                    script=data["script"],
                    media_url=data["media_url"],
                ),
            ),
            success_message="Content created.",
        )
        return super().form_valid(form) if created else self.form_invalid(form)


class ContentDetailView(CapabilityRequiredMixin, DetailView):
    required_capability = Capability.ACCESS_INTERNAL
    template_name = "production/content_detail.html"

    def get_queryset(self):
        return visible_content(actor_for(self.request.membership)).select_related("client", "owner")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        latest = self.object.versions.order_by("-number").first()
        context["latest"] = latest
        context["versions"] = self.object.versions.all()
        context["approvals"] = self.object.approvals.select_related("version", "actor")
        context["version_form"] = ContentVersionForm(
            initial={
                "caption": latest.caption,
                "cta": latest.cta,
                "script": latest.script,
                "media_url": latest.media_url,
            }
        )
        context["action_form"] = ContentActionForm()
        context["approval_progress"] = client_approval_progress(self.object)
        context["planned_form"] = PlannedDateForm(initial={"planned_for": self.object.planned_for})
        comments = list(self.object.comments.select_related("author"))
        for comment in comments:
            comment.mine = comment.author_id == self.request.user.pk
        context["comments"] = comments
        context["actions"] = _available_actions(actor_for(self.request.membership), self.object.state)
        # A change to the planned date or the text asks for confirmation while the client approval counts (PRO-024).
        context["client_approved_now"] = bool(context["approval_progress"] and context["approval_progress"]["approved"])
        return context


COMPARED_FIELDS = ("caption", "cta", "script", "media_url")


class ContentCompareView(CapabilityRequiredMixin, View):
    """Two versions of a piece side by side, read-only (TD-31, PRO-004 PROPOSAL).

    ?from=<number>&to=<number>; by default the last two versions. Versions are read
    through the piece, so a version of another piece cannot be opened.
    """

    required_capability = Capability.ACCESS_INTERNAL
    template_name = "production/content_compare.html"

    def get(self, request, pk):
        content = get_object_or_404(visible_content(actor_for(request.membership)), pk=pk)
        versions = list(content.versions.order_by("number"))
        context = {"content": content, "versions": versions, "rows": []}
        if len(versions) < 2:
            return render(request, self.template_name, context)

        by_number = {version.number: version for version in versions}
        left = self._version(request.GET.get("from"), by_number, versions[-2])
        right = self._version(request.GET.get("to"), by_number, versions[-1])
        labels = {
            "caption": gettext("Caption"),
            "cta": gettext("Call to action (CTA)"),
            "script": gettext("Script"),
            "media_url": gettext("Media link"),
        }
        context["left"] = left
        context["right"] = right
        context["rows"] = [
            {
                "label": labels[field],
                "left": getattr(left, field),
                "right": getattr(right, field),
                "changed": getattr(left, field) != getattr(right, field),
            }
            for field in COMPARED_FIELDS
        ]
        return render(request, self.template_name, context)

    @staticmethod
    def _version(raw, by_number, default):
        if raw in (None, ""):
            return default
        try:
            return by_number[int(raw)]
        except (ValueError, KeyError):
            raise Http404 from None


class ContentVersionView(CapabilityRequiredMixin, View):
    """Receives the form that saves a new version of a piece."""

    required_capability = Capability.EDIT_CONTENT
    http_method_names = ["post"]

    def post(self, request, pk):
        form = ContentVersionForm(request.POST)
        if not form.is_valid():
            messages.error(request, gettext("Check the version fields."))
        else:
            previous = ContentItem.objects.filter(pk=pk).values_list("state", flat=True).first()
            run_action(
                request,
                lambda: build_content_service().add_version(
                    actor_for(request.membership),
                    pk,
                    VersionData(**form.cleaned_data),
                    confirmed=request.POST.get("confirmed") == "1",
                ),
                success_message="New version saved.",
            )
            # PRO-013: a change after client review or approval sends the piece back to internal review,
            # and the client approval no longer applies to the new version. Say so, so nobody is surprised.
            if previous in (ContentState.APPROVED.value, ContentState.CLIENT_REVIEW.value):
                current = ContentItem.objects.filter(pk=pk).values_list("state", flat=True).first()
                if current == ContentState.INTERNAL_REVIEW.value:
                    messages.warning(
                        request,
                        gettext(
                            "The client approval no longer applies to this version. "
                            "The piece is back in internal review, and the client must approve the new version again."
                        ),
                    )
        return redirect("content_detail", pk=pk)


# Each action name maps to one service call. The URL is /content/<pk>/action/<name>/
ACTION_HANDLERS = {
    "plan": lambda s, a, i, d: s.move_to(a, i, ContentState.PLANNED),
    "start_production": lambda s, a, i, d: s.move_to(a, i, ContentState.IN_PRODUCTION),
    "send_internal_review": lambda s, a, i, d: s.move_to(a, i, ContentState.INTERNAL_REVIEW),
    "approve_internal": lambda s, a, i, d: s.decide_internal(a, i, approve=True, comment=d["comment"]),
    "reject_internal": lambda s, a, i, d: s.decide_internal(a, i, approve=False, comment=d["comment"]),
    "schedule": lambda s, a, i, d: s.schedule(a, i, when=d["scheduled_for"]),
    "undo_publish": lambda s, a, i, d: s.undo_publish(a, i, reason=d["comment"]),
    "unschedule": lambda s, a, i, d: s.unschedule(a, i),
    "mark_published": lambda s, a, i, d: s.mark_published(a, i, url=d["link"]),
    "mark_failed": lambda s, a, i, d: s.mark_failed(a, i, reason=d["comment"]),
}


class ContentActionView(CapabilityRequiredMixin, View):
    required_capability = Capability.ACCESS_INTERNAL
    http_method_names = ["post"]

    def post(self, request, pk, action):
        handler = ACTION_HANDLERS.get(action)
        if handler is None:
            raise Http404("Unknown action.")

        form = ContentActionForm(request.POST)
        if not form.is_valid():
            messages.error(request, gettext("Check the fields you entered."))
        else:
            run_action(
                request,
                lambda: handler(build_content_service(), actor_for(request.membership), pk, form.cleaned_data),
                success_message="Action recorded.",
            )
        # The board sends "next" when a card is dragged, so the person stays on the board.
        next_url = request.POST.get("next", "")
        if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            return redirect(next_url)
        return redirect("content_detail", pk=pk)


class ContentRescheduleView(CapabilityRequiredMixin, View):
    """Changes the planned date of a piece. Used by the form on the piece and by drag on the calendar (PRO-015)."""

    required_capability = Capability.EDIT_CONTENT
    http_method_names = ["post"]

    def post(self, request, pk):
        form = PlannedDateForm(request.POST)
        if not form.is_valid():
            messages.error(request, gettext("Check the date and the reason."))
        else:
            run_action(
                request,
                lambda: build_content_service().reschedule(
                    actor_for(request.membership),
                    pk,
                    when=form.cleaned_data["planned_for"],
                    reason=form.cleaned_data["reason"],
                    confirmed=request.POST.get("confirmed") == "1",
                ),
                success_message="Planned date changed.",
            )
        return redirect("content_detail", pk=pk)


class ContentCommentView(CapabilityRequiredMixin, View):
    """A team comment on a piece. Mentioned members are notified (PRO-004, NTF-006)."""

    required_capability = Capability.ACCESS_INTERNAL
    http_method_names = ["post"]

    def post(self, request, pk):
        content = get_object_or_404(visible_content(actor_for(request.membership)), pk=pk)
        body = request.POST.get("body", "").strip()
        if not body or len(body) > 2000:
            messages.error(request, gettext("Write a comment of up to 2000 characters."))
        else:
            add_comment(content, request.user, body)
            messages.success(request, gettext("Comment added."))
        return redirect("content_detail", pk=pk)


class CommentEditMixin(CapabilityRequiredMixin):
    """Finds a comment the person can see on a piece they can see (404), and checks authorship (403)."""

    required_capability = Capability.ACCESS_INTERNAL

    def get_comment(self, request, pk, comment_pk):
        from .models import Comment

        content = get_object_or_404(visible_content(actor_for(request.membership)), pk=pk)
        comment = get_object_or_404(Comment, pk=comment_pk, content=content)
        if not can_change_comment(comment, request.user):
            raise PermissionDenied
        return content, comment


class ContentCommentEditView(CommentEditMixin, View):
    """The author edits their own comment (TD-S13, PROPOSAL)."""

    template_name = "production/comment_edit.html"

    def get(self, request, pk, comment_pk):
        content, comment = self.get_comment(request, pk, comment_pk)
        return render(request, self.template_name, {"content": content, "comment": comment})

    def post(self, request, pk, comment_pk):
        content, comment = self.get_comment(request, pk, comment_pk)
        body = request.POST.get("body", "").strip()
        if not body or len(body) > 2000:
            messages.error(request, gettext("Write a comment of up to 2000 characters."))
            return render(request, self.template_name, {"content": content, "comment": comment}, status=400)
        update_comment(comment, body)
        messages.success(request, gettext("Comment updated."))
        return redirect("content_detail", pk=pk)


class ContentCommentDeleteView(CommentEditMixin, View):
    """The author removes their own comment (TD-S13, PROPOSAL). POST only."""

    http_method_names = ["post"]

    def post(self, request, pk, comment_pk):
        _content, comment = self.get_comment(request, pk, comment_pk)
        delete_comment(comment)
        messages.success(request, gettext("Comment removed."))
        return redirect("content_detail", pk=pk)
