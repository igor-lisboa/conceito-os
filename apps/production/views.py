"""Web layer for internal users. Views translate HTTP into service calls and back.

They hold no business rules: they read the form, call ContentService, and show
the result. Errors are translated by core/http.py.
"""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import DetailView, FormView, ListView

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability, has_capability
from apps.clients.campaigns import selectable_campaigns
from apps.clients.queries import client_from_query, pick
from apps.core.actors import actor_for
from apps.core.breadcrumbs import crumbs
from apps.core.chat import can_edit_now, deleted_view
from apps.core.choices import translated_choices
from apps.core.exceptions import DomainError
from apps.core.http import action_error, run_action, translated_message
from apps.core.models import AuditEvent
from apps.core.pagination import LIST_PAGE_SIZE
from apps.tasks.queries import visible_tasks

from .approval_progress import team_progress
from .board import client_approver_choices, drop_targets
from .board_settings import active_columns, column_label
from .comments import (
    add_chat_message,
    add_comment,
    can_change_comment,
    chat_messages,
    delete_comment,
    mark_post_messages,
    update_comment,
)
from .composition import build_content_service
from .domain.board import ColumnKind
from .domain.content import Network, VersionData
from .domain.states import ContentState, state_after_edit
from .forms import (
    BoardMoveForm,
    ContentActionForm,
    ContentForm,
    ContentListFilterForm,
    ContentVersionForm,
    ManualApprovalForm,
    PlannedDateForm,
    PostInformationForm,
    PostMediaForm,
    PublishedLinksForm,
    format_values,
    with_client_approval,
)
from .models import CommentKind, ContentItem
from .post_views import viewer_name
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


def _locked_reason(state):
    """Why what the client sees cannot change now, or "" when it can. The service refuses it too (PRO-013)."""
    try:
        state_after_edit(ContentState(state))
    except DomainError as error:
        return translated_message(error)
    return ""


# UXC-47: a person with no button to press still reads what the post is waiting for.
WHO_ACTS_NEXT = {
    ContentState.INTERNAL_REVIEW.value: _("Waiting for the internal review of an owner or account manager."),
    ContentState.CLIENT_REVIEW.value: _("Waiting for the client's decision."),
    ContentState.APPROVED.value: _("Approved. An owner or account manager schedules it."),
    ContentState.SCHEDULED.value: _("Scheduled. An owner or account manager records the publication."),
    ContentState.PUBLISHED.value: _("Published. There is nothing left to do."),
}


class ContentListView(CapabilityRequiredMixin, ListView):
    required_capability = Capability.ACCESS_INTERNAL
    template_name = "production/content_list.html"
    context_object_name = "items"
    paginate_by = LIST_PAGE_SIZE  # Igor, 2026-12-28: every post is reachable, a page at a time.

    def get_queryset(self):
        self.filter_form = ContentListFilterForm(self.request.GET or None, membership=self.request.membership)
        queryset = with_client_approval(
            visible_content(actor_for(self.request.membership)).select_related("client")
        )
        return self.filter_form.apply(queryset)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = self.filter_form
        # Only people who may create a post see the button (CREATE_CONTENT; the server checks it again).
        context["can_create"] = has_capability(self.request.membership, Capability.CREATE_CONTENT)
        # The Deleted page is for owners and managers (D-137).
        context["can_see_deleted"] = has_capability(self.request.membership, Capability.APPROVE_INTERNAL)
        return context


class ContentCreateView(CapabilityRequiredMixin, FormView):
    required_capability = Capability.CREATE_CONTENT
    template_name = "production/content_form.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["breadcrumbs"] = crumbs((_("Content"), reverse("content_list")), (_("New content"), None))
        return context
    form_class = ContentForm
    success_url = reverse_lazy("content_list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["membership"] = self.request.membership
        return kwargs

    def get_initial(self):
        """The page the person came from fills its client and campaign. A value they cannot use is ignored."""
        initial = super().get_initial()
        client = client_from_query(self.request, "client")
        if client is not None:
            initial["client"] = client.pk
            campaign = pick(selectable_campaigns(self.request.membership), self.request.GET.get("campaign"))
            if campaign is not None and campaign.client_id == client.pk:
                initial["campaign"] = campaign.pk
        return initial

    def form_valid(self, form):
        data = form.cleaned_data
        actor = actor_for(self.request.membership)
        service = build_content_service()
        new_ids = []

        def create():
            new_ids.append(service.create(
                actor,
                client_id=data["client"].pk,
                title=data["title"],
                networks=data["networks"],
                network_formats=data["network_formats"],
                network_accounts=data["network_accounts"],
                assignee_ids=[user.pk for user in data["assignees"]],
                planned_for=data["planned_for"],
                card_text=data["card_text"],
                art_reference=data["art_reference"],
                campaign_id=data["campaign"].pk if data.get("campaign") else None,
                version=VersionData(
                    caption=data["caption"],
                    cta=data["cta"],
                    script=data["script"],
                    media_url=data["media_url"],
                ),
            ))

        if not run_action(self.request, create, success_message="Content created."):
            return self.form_invalid(form)
        if self.request.POST.get("send_to_review") == "1":
            # The post is already saved: if it cannot be sent, the message says why and the post stays as a draft.
            run_action(
                self.request,
                lambda: service.send_new_to_review(actor, new_ids[0]),
                success_message="Sent to internal review.",
            )
            return redirect("content_detail", pk=new_ids[0])
        return super().form_valid(form)


class ContentDetailView(CapabilityRequiredMixin, DetailView):
    required_capability = Capability.ACCESS_INTERNAL
    template_name = "production/content_detail.html"

    def get_queryset(self):
        return visible_content(actor_for(self.request.membership)).select_related("client").prefetch_related(
            "assignees", "networks"
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        latest = self.object.versions.order_by("-number").first()
        context["latest"] = latest
        context["breadcrumbs"] = crumbs(
            (_("Content"), reverse("content_list")),
            (self.object.title, None),
        )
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
        context["action_form"] = ContentActionForm(link_accounts=self.object.link_accounts)
        # UXC-62: the tasks attached to this post, only those the person can see.
        context["tasks"] = visible_tasks(self.request.membership).filter(content=self.object).order_by("due_date", "id")
        context["approval_progress"] = client_approval_progress(self.object)
        context["team_progress"] = team_progress(self.object, self.object.state)
        context["can_approve"] = has_capability(actor_for(self.request.membership), Capability.APPROVE_INTERNAL)
        context["manual_approval_form"] = ManualApprovalForm(
            approver_choices=client_approver_choices(self.object.organization_id, self.object.client_id),
        )
        context["planned_form"] = PlannedDateForm(initial={"planned_for": self.object.planned_for})
        comments = list(self.object.comments.select_related("author"))
        for comment in comments:
            comment.mine = comment.author_id == self.request.user.pk
            # A chat message is final after a minute (D-168); an internal note can always be edited by its author.
            comment.can_edit = comment.mine and (comment.kind != CommentKind.CHAT or can_edit_now(comment))
        context["comments"] = comments
        context["actions"] = _available_actions(actor_for(self.request.membership), self.object.state)
        context["can_edit"] = has_capability(actor_for(self.request.membership), Capability.EDIT_CONTENT)
        # A change to the planned date or the text asks for confirmation while the client approval counts (PRO-024).
        actor = actor_for(self.request.membership)
        context["can_create"] = has_capability(actor, Capability.CREATE_CONTENT)
        context["locked_reason"] = _locked_reason(self.object.state)
        if not any(shown for name, shown in context["actions"].items() if name != "reschedule"):
            context["who_acts_next"] = WHO_ACTS_NEXT.get(self.object.state, "")
        context["client_approved_now"] = bool(context["approval_progress"] and context["approval_progress"]["approved"])
        return context


# Title, networks and formats come first (G-51: every version keeps them). Networks and formats show their labels.
COMPARED_FIELDS = ("title", "networks", "accounts", "formats", "caption", "cta", "script", "media_url")


def _as_sets(network_accounts):
    """The accounts without their order, to know if the choice changed."""
    return {code: set(chosen) for code, chosen in network_accounts.items() if chosen}


def _compared_value(version, field):
    if field == "formats":
        return version.formats_display
    if field == "accounts":
        return version.accounts_display
    value = getattr(version, field)
    if field == "networks":
        names = dict(translated_choices(Network))
        return ", ".join(str(names.get(code, code)) for code in value.split(",") if code)
    return value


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
        context = {
            "content": content,
            "versions": versions,
            "rows": [],
            "breadcrumbs": crumbs(
                (_("Content"), reverse("content_list")),
                (content.title, reverse("content_detail", args=[content.pk])),
                (_("Compare versions"), None),
            ),
        }
        if len(versions) < 2:
            return render(request, self.template_name, context)

        by_number = {version.number: version for version in versions}
        left = self._version(request.GET.get("from"), by_number, versions[-2])
        right = self._version(request.GET.get("to"), by_number, versions[-1])
        labels = {
            "title": gettext("Title"),
            "networks": gettext("Networks"),
            "accounts": gettext("Accounts"),
            "formats": gettext("Formats"),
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
                "left": _compared_value(left, field),
                "right": _compared_value(right, field),
                "changed": _compared_value(left, field) != _compared_value(right, field),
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
            previous = ContentItem.objects.filter(
                pk=pk, organization=request.membership.organization
            ).values_list("state", flat=True).first()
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
                current = ContentItem.objects.filter(
                    pk=pk, organization=request.membership.organization
                ).values_list("state", flat=True).first()
                if current == ContentState.INTERNAL_REVIEW.value:
                    messages.warning(
                        request,
                        gettext(
                            "The client approval no longer applies to this version. "
                            "The piece is back in internal review, and the client must approve the new version again."
                        ),
                    )
        return redirect("content_detail", pk=pk)


POST_TABS = ("information", "media", "status", "feedbacks")
TAB_LABELS = {
    "information": _("Information"),
    "media": _("Media links"),
    "status": _("Status"),
    "feedbacks": _("Feedbacks"),
}

# What the Status tab lists from the audit log (the history is kept for the team, never shown to the client).
HISTORY_LIMIT = 100
HISTORY_LABELS = {
    "content.created": _("Created"),
    "content.state_changed": _("Stage changed"),
    "content.planned_date_changed": _("Planned date changed"),
    "content.version_added": _("New version saved"),
    "content.approval_recorded": _("Approval recorded"),
    "content.client_approval_removed": _("Client approval removed"),
    "content.details_changed": _("Internal fields changed"),
    "content.moved": _("Card moved"),
}
# The names people see for the internal fields the audit log keeps as identifiers.
INTERNAL_FIELD_LABELS = {
    "assignee_ids": _("Assignees"),
    "campaign_id": _("Campaign"),
    "card_text": _("Card text"),
    "art_reference": _("Art reference"),
}


class ContentEditView(CapabilityRequiredMixin, View):
    """The post page with tabs: Information, Media links, Status and Feedbacks (DLV-033, PRO-050).

    GET shows one tab. POST saves the Information or Media tab. Only changes the client sees make a
    new version (PRO-051); internal fields are saved without one. The service checks every rule again.
    """

    required_capability = Capability.ACCESS_INTERNAL
    template_name = "production/content_edit.html"

    def load(self, request, pk):
        return get_object_or_404(
            visible_content(actor_for(request.membership))
            .select_related("client", "campaign")
            .prefetch_related("assignees", "networks"),
            pk=pk,
        )

    def get(self, request, pk):
        content = self.load(request, pk)
        tab = request.GET.get("tab", "information")
        if tab not in POST_TABS:
            tab = "information"
        return self.render_tab(request, content, tab)

    def post(self, request, pk):
        actor = actor_for(request.membership)
        if not has_capability(actor, Capability.EDIT_CONTENT):
            raise PermissionDenied("You cannot change this post.")
        content = self.load(request, pk)
        if request.POST.get("tab") == "media":
            return self.save_media(request, content)
        return self.save_information(request, content)

    # --- saving ------------------------------------------------------------

    def save_information(self, request, content):
        actor = actor_for(request.membership)
        form = PostInformationForm(
            request.POST, membership=request.membership, content=content, initial=self._saved_values(content),
            locked=bool(_locked_reason(content.state)),
        )
        if not form.is_valid():
            return self.render_tab(request, content, "information", information_form=form, status=400)

        data = form.cleaned_data
        latest = content.versions.order_by("-number").first()
        base = data.get("base_version")
        if base is not None and base != latest.number:
            # PRO-011 (D-122, 2A): someone saved after this form was opened. Nothing is saved, the typed text stays
            # in the form, and the base is not moved on, so a second save is refused until the page is reloaded.
            messages.error(
                request,
                gettext(
                    "Someone saved this post after you opened it, so your changes were not saved. "
                    "Your text is still in the form: copy it, reload the page to see the newer version, "
                    "then add your change again."
                ),
            )
            return self.render_tab(request, content, "information", information_form=form, status=409)
        visible = (
            data["title"] != content.title
            or sorted(data["networks"]) != sorted(n.network for n in content.networks.all())
            or data["network_formats"] != content.formats_by_network
            or _as_sets(data["network_accounts"]) != _as_sets(content.network_accounts)
            or data["caption"] != latest.caption
            or data["cta"] != latest.cta
            or data["script"] != latest.script
        )
        confirmed = request.POST.get("confirmed") == "1"
        service = build_content_service()
        if visible:
            previous_state = content.state
            saved = run_action(
                request,
                lambda: service.add_version(
                    actor,
                    content.pk,
                    VersionData(
                        title=data["title"],
                        network_formats=data["network_formats"],
                        network_accounts=data["network_accounts"],
                        networks=tuple(sorted(data["networks"])),
                        caption=data["caption"],
                        cta=data["cta"],
                        script=data["script"],
                        media_url=latest.media_url,
                    ),
                    confirmed=confirmed,
                ),
                success_message="Post saved.",
            )
            if not saved:
                return self.render_tab(request, content, "information", information_form=form, status=400)
            _warn_if_approval_removed(request, previous_state, content.pk)

        saved = run_action(
            request,
            lambda: service.update_details(
                actor,
                content.pk,
                assignee_ids=[user.pk for user in data["assignees"]],
                campaign_id=data["campaign"].pk if data.get("campaign") else None,
                card_text=data["card_text"],
                art_reference=data["art_reference"],
            ),
            success_message="Post saved.",
        )
        if not saved:
            return self.render_tab(request, content, "information", information_form=form, status=400)
        return redirect(_edit_url(content.pk, "information"))

    def save_media(self, request, content):
        actor = actor_for(request.membership)
        form = PostMediaForm(request.POST)
        if not form.is_valid():
            return self.render_tab(request, content, "media", media_form=form, status=400)
        latest = content.versions.order_by("-number").first()
        media_url = form.cleaned_data["media_url"]
        if media_url == latest.media_url:
            messages.info(request, gettext("Nothing changed."))
            return redirect(_edit_url(content.pk, "media"))
        previous_state = content.state
        saved = run_action(
            request,
            lambda: build_content_service().add_version(
                actor,
                content.pk,
                VersionData(
                    title=content.title,
                    network_formats=content.formats_by_network,
                    networks=tuple(sorted(n.network for n in content.networks.all())),
                    caption=latest.caption,
                    cta=latest.cta,
                    script=latest.script,
                    media_url=media_url,
                ),
                confirmed=request.POST.get("confirmed") == "1",
            ),
            success_message="Media link saved as a new version.",
        )
        if not saved:
            return self.render_tab(request, content, "media", media_form=form, status=400)
        _warn_if_approval_removed(request, previous_state, content.pk)
        return redirect(_edit_url(content.pk, "media"))

    # --- showing -----------------------------------------------------------

    @staticmethod
    def _saved_values(content):
        latest = content.versions.order_by("-number").first()
        return {
            "title": content.title,
            "networks": [n.network for n in content.networks.all()],
            "formats": format_values(content.formats_by_network),
            "accounts": [item for chosen in content.network_accounts.values() for item in chosen],
            "base_version": latest.number,
            "caption": latest.caption,
            "cta": latest.cta,
            "script": latest.script,
            "assignees": [user.pk for user in content.assignees.all()],
            "campaign": content.campaign_id,
            "card_text": content.card_text,
            "art_reference": content.art_reference,
        }

    def render_tab(self, request, content, tab, *, information_form=None, media_form=None, status=200):
        actor = actor_for(request.membership)
        latest = content.versions.order_by("-number").first()
        progress = client_approval_progress(content)
        if information_form is None and tab == "information":
            information_form = PostInformationForm(
                membership=request.membership,
                content=content,
                locked=bool(_locked_reason(content.state)),
                initial=self._saved_values(content),
            )
        if media_form is None and tab == "media":
            media_form = PostMediaForm(initial={"media_url": latest.media_url})

        context = {
            "object": content,
            "latest": latest,
            "tab": tab,
            "tabs": [(name, _edit_url(content.pk, name), TAB_LABELS[name]) for name in POST_TABS],
            "information_form": information_form,
            "media_form": media_form,
            "client_approved_now": bool(progress and progress["approved"]),
            "can_edit": has_capability(actor, Capability.EDIT_CONTENT),
            "locked_reason": _locked_reason(content.state),
            "comments_next": _edit_url(content.pk, tab),
            "breadcrumbs": crumbs(
                (_("Content"), reverse("content_list")),
                (content.title, reverse("content_detail", args=[content.pk])),
                (_("Edit"), None),
            ),
        }
        if tab == "status":
            # Internal notes only: they are never in the chat the client sees (D-63).
            context["internal_notes"] = list(content.comments.filter(kind=CommentKind.NOTE).select_related("author"))
        if tab == "feedbacks":
            deleted = deleted_view(request, chat_messages(content, with_deleted=True))
            thread = chat_messages(content, with_deleted=deleted["showing_deleted"])
            context.update(deleted)
            context["chat_messages"] = mark_post_messages(thread, request.user, content, "team")
            context["feedbacks_url"] = _edit_url(content.pk, "feedbacks")
        if tab == "status":
            actor_flags = {
                "can_edit": has_capability(actor, Capability.EDIT_CONTENT),
                "can_approve": has_capability(actor, Capability.APPROVE_INTERNAL),
                "can_schedule": has_capability(actor, Capability.SCHEDULE_CONTENT),
            }
            targets = drop_targets(
                content.state, content.column_id, active_columns(content.organization_id), **actor_flags
            )
            # The column chips of the Status tab apply the same rules as a drop on the board (PRO-050).
            context["move_targets"] = [{"pk": column.pk, "label": column_label(column)} for column in targets]
            # Only what the offered columns ask for: a creative is never asked for an approval, a date or a link.
            kinds = {column.kind for column in targets}
            context["asks_reason"] = bool(kinds & {ColumnKind.ADJUSTMENT.value, ColumnKind.APPROVED.value})
            context["asks_date"] = ColumnKind.SCHEDULED.value in kinds
            if ColumnKind.APPROVED.value in kinds:
                context["move_approvers"] = client_approver_choices(content.organization_id, content.client_id)
            if ColumnKind.PUBLISHED.value in kinds:
                context["link_fields"] = PublishedLinksForm(link_accounts=content.link_accounts).link_fields()
            context["move_url"] = reverse("content_move", args=[content.pk])
            context["move_next"] = _edit_url(content.pk, "status")
            context["history"] = _history(content)
        return render(request, self.template_name, context, status=status)


def _edit_url(pk, tab):
    return f"{reverse('content_edit', args=[pk])}?tab={tab}"


def _history(content):
    """What happened to the post, newest first: the audit log and who saw it (PRO-037, PRO-045). Team only."""
    events = AuditEvent.objects.filter(
        organization_id=content.organization_id, entity_type="ContentItem", entity_id=content.pk,
        action__in=HISTORY_LABELS,
    ).select_related("actor")
    rows = [
        {
            "at": event.created_at,
            "actor": event.actor.email if event.actor else "",
            "label": HISTORY_LABELS[event.action],
            "detail": _history_detail(event),
        }
        for event in events.order_by("-created_at")[:HISTORY_LIMIT]
    ]
    views = content.approval_views.select_related("viewer", "version").order_by("-created_at")
    rows += [
        {
            "at": view.created_at,
            "actor": viewer_name(view),
            "label": _("Seen by the client"),
            "detail": gettext("Version %(number)d") % {"number": view.version.number},
        }
        for view in views[:HISTORY_LIMIT]
    ]
    return sorted(rows, key=lambda row: row["at"], reverse=True)[:HISTORY_LIMIT]


def _history_detail(event):
    if event.action == "content.state_changed":
        labels = dict(translated_choices(ContentState))
        before, after = event.metadata.get("from", ""), event.metadata.get("to", "")
        return f"{labels.get(before, before)} → {labels.get(after, after)}"
    if event.action == "content.planned_date_changed":
        return event.metadata.get("reason", "")
    if event.action == "content.details_changed":
        return ", ".join(str(INTERNAL_FIELD_LABELS.get(name, name)) for name in event.metadata.get("fields", []))
    if event.action == "content.moved":
        detail = f"{event.metadata.get('from_column', '')} → {event.metadata.get('to_column', '')}"
        reason = event.metadata.get("reason", "")
        return f"{detail} · {reason}" if reason else detail
    return ""


def _warn_if_approval_removed(request, previous_state, pk):
    """PRO-013: a change after client review or approval sends the piece back to internal review."""
    if previous_state in (ContentState.APPROVED, ContentState.CLIENT_REVIEW):
        current = ContentItem.objects.filter(
            pk=pk, organization=request.membership.organization
        ).values_list("state", flat=True).first()
        if current == ContentState.INTERNAL_REVIEW.value:
            messages.warning(
                request,
                gettext(
                    "The client approval no longer applies to this version. "
                    "The piece is back in internal review, and the client must approve the new version again."
                ),
            )


class ContentManualApprovalView(CapabilityRequiredMixin, View):
    """The team records approvals the client gave outside the platform (DLV-035, PRO-039). POST only."""

    required_capability = Capability.ACCESS_INTERNAL
    http_method_names = ["post"]

    def post(self, request, pk):
        membership = request.membership
        actor = actor_for(membership)
        content = get_object_or_404(visible_content(actor), pk=pk)
        form = ManualApprovalForm(
            request.POST,
            approver_choices=client_approver_choices(membership.organization_id, content.client_id),
        )
        if not form.is_valid():
            messages.error(request, gettext("Check the fields you entered."))
        else:
            data = form.cleaned_data
            run_action(
                request,
                lambda: build_content_service().record_manual_approval(
                    actor, pk, approver_ids=data["approvers"], reason=data["reason"],
                ),
                success_message="Approval recorded.",
            )
        return redirect("content_detail", pk=pk)


class ContentMoveView(CapabilityRequiredMixin, View):
    """A drop on the board, or a column picked on the Status tab (DLV-034, PRO-034 to PRO-042). POST only.

    The form carries what the column asks for; the service checks who may move the card and the rules.
    """

    required_capability = Capability.ACCESS_INTERNAL
    http_method_names = ["post"]

    def post(self, request, pk):
        membership = request.membership
        actor = actor_for(membership)
        content = get_object_or_404(visible_content(actor), pk=pk)
        form = BoardMoveForm(
            request.POST,
            link_accounts=content.link_accounts,
            approver_choices=client_approver_choices(membership.organization_id, content.client_id),
        )
        error = gettext("Check the fields you entered.")
        if form.is_valid():
            data = form.cleaned_data
            error = action_error(
                lambda: build_content_service().move_card(
                    actor,
                    pk,
                    column_id=data["column"],
                    reason=data["reason"],
                    when=data["scheduled_for"],
                    link=data["link"],
                    links=data["links"],
                    approver_ids=data["approvers"],
                    confirmed=data["confirmed"],
                )
            )
        if request.headers.get("X-Requested-With") == "fetch":  # the board moves the card without a reload (PRO-060)
            return JsonResponse(
                {"ok": not error, "message": error or gettext("Card moved.")}, status=400 if error else 200
            )
        if error:
            messages.error(request, error)
        else:
            messages.success(request, gettext("Card moved."))
        next_url = request.POST.get("next", "")
        if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            return redirect(next_url)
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
    "mark_published": lambda s, a, i, d: s.mark_published(a, i, url=d["link"], links=d["links"]),
    "mark_failed": lambda s, a, i, d: s.mark_failed(a, i, reason=d["comment"]),
}


class ContentActionView(CapabilityRequiredMixin, View):
    required_capability = Capability.ACCESS_INTERNAL
    http_method_names = ["post"]

    def post(self, request, pk, action):
        handler = ACTION_HANDLERS.get(action)
        if handler is None:
            raise Http404("Unknown action.")

        content = get_object_or_404(visible_content(actor_for(request.membership)), pk=pk)
        form = ContentActionForm(request.POST, link_accounts=content.link_accounts)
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
        # The edit page sends "next" so the person stays on the Status tab.
        next_url = request.POST.get("next", "")
        if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            return redirect(next_url)
        return redirect("content_detail", pk=pk)


class ContentChatView(CapabilityRequiredMixin, View):
    """A team message in the post chat (D-63, POR-024). The client sees it; it is not an internal note."""

    required_capability = Capability.ACCESS_INTERNAL
    http_method_names = ["post"]

    def post(self, request, pk):
        content = get_object_or_404(visible_content(actor_for(request.membership)), pk=pk)
        body = request.POST.get("body", "").strip()
        if not body or len(body) > 2000:
            messages.error(request, gettext("Write a comment of up to 2000 characters."))
        else:
            add_chat_message(content, body, author=request.user)
            messages.success(request, gettext("Message sent."))
        next_url = request.POST.get("next", "")
        if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            return redirect(next_url)
        return redirect(_edit_url(pk, "feedbacks"))


class ContentChatThreadView(CapabilityRequiredMixin, View):
    """The post chat as a fragment, read every few seconds by the browser (DLV-046, POR-026)."""

    required_capability = Capability.ACCESS_INTERNAL
    http_method_names = ["get"]

    def get(self, request, pk):
        content = get_object_or_404(visible_content(actor_for(request.membership)), pk=pk)
        showing = deleted_view(request, chat_messages(content, with_deleted=True))["showing_deleted"]
        thread = mark_post_messages(chat_messages(content, with_deleted=showing), request.user, content, "team")
        return render(request, "components/chat_thread.html", {"thread_messages": thread})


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


def _comment_crumbs(content, current):
    return crumbs(
        (_("Content"), reverse("content_list")),
        (content.title, reverse("content_detail", args=[content.pk])),
        (current, None),
    )


class ContentCommentEditView(CommentEditMixin, View):
    """The author edits their own comment (TD-S13, PROPOSAL)."""

    template_name = "production/comment_edit.html"

    def get(self, request, pk, comment_pk):
        content, comment = self.get_comment(request, pk, comment_pk)
        return render(
            request,
            self.template_name,
            {"content": content, "comment": comment, "breadcrumbs": _comment_crumbs(content, _("Edit comment"))},
        )

    def post(self, request, pk, comment_pk):
        content, comment = self.get_comment(request, pk, comment_pk)
        body = request.POST.get("body", "").strip()
        if not body or len(body) > 2000:
            messages.error(request, gettext("Write a comment of up to 2000 characters."))
            return render(request, self.template_name, {"content": content, "comment": comment}, status=400)
        run_action(request, lambda: update_comment(comment, body), "Message updated.")
        return redirect("content_detail", pk=pk)


class ContentCommentDeleteView(CommentEditMixin, View):
    """The author removes their own comment (TD-S13, PROPOSAL). POST only."""

    http_method_names = ["post"]

    def post(self, request, pk, comment_pk):
        _content, comment = self.get_comment(request, pk, comment_pk)
        delete_comment(comment)
        messages.success(request, gettext("Comment removed."))
        return redirect("content_detail", pk=pk)


class ContentApprovalProgressView(CapabilityRequiredMixin, DetailView):
    """The read-only approval picture of one piece, refreshed by polling (DLV-046, PRO-044, PRO-045).

    Same visibility as the piece page: another organization's piece or a piece the person cannot see is 404.
    The manual-approval form is not part of it, so a half-typed reason is never replaced.
    """

    required_capability = Capability.ACCESS_INTERNAL
    template_name = "components/approval_progress.html"

    def get_queryset(self):
        return visible_content(actor_for(self.request.membership))

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["team_progress"] = team_progress(self.object, self.object.state)
        return context

