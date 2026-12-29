"""A client's campaigns: the list by moment, one campaign's page, and the team's chat about it (CAL-001, D-169).

Visibility follows the client wall (SEC-017): a client the person cannot see is "not found". The chat is for the
team only: every route here needs ACCESS_INTERNAL, and nothing in the portal or on an approval link reads it.
"""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views import View

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability, has_capability
from apps.core.actors import actor_for
from apps.core.audit import record_event
from apps.core.breadcrumbs import crumbs
from apps.core.chat import deleted_view, set_controls
from apps.core.exceptions import NotFound
from apps.core.http import run_action
from apps.core.pagination import paged
from apps.core.timezones import company_today
from apps.production.queries import visible_content

from . import campaigns
from .forms import CampaignForm
from .models import CampaignMessage
from .queries import visible_clients

MOMENT_LABELS = {
    campaigns.ACTIVE: _("Running"),
    campaigns.UPCOMING: _("Upcoming"),
    campaigns.PAST: _("Past"),
    campaigns.DELETED: _("Deleted"),
}
MOMENT_EMPTY = {
    campaigns.ACTIVE: _("No active campaign."),
    campaigns.UPCOMING: _("No upcoming campaign."),
    campaigns.PAST: _("No past campaign."),
    campaigns.DELETED: _("No deleted campaign."),
}


def _trail(client, *rest):
    return crumbs(
        (_("Clients"), reverse("client_list")),
        (client.name, reverse("client_detail", args=[client.pk])),
        *rest,
    )


class ClientCampaignsView(CapabilityRequiredMixin, View):
    """All campaigns of a client, one tab per moment, and the form to add one."""

    required_capability = Capability.ACCESS_INTERNAL
    template_name = "clients/campaigns.html"

    def get(self, request, pk):
        client_record = get_object_or_404(visible_clients(request.membership), pk=pk)
        return self._render(request, client_record, CampaignForm())

    def post(self, request, pk):
        client_record = get_object_or_404(visible_clients(request.membership), pk=pk)
        if not has_capability(request.membership, Capability.CREATE_CONTENT):
            raise PermissionDenied
        form = CampaignForm(request.POST)
        if form.is_valid():
            campaign = form.save(commit=False)
            campaign.organization = request.membership.organization
            campaign.client = client_record
            campaign.save()
            _record(request, "campaign.created", campaign)
            messages.success(request, gettext("Campaign created."))
            return redirect("campaign_detail", pk=client_record.pk, campaign_pk=campaign.pk)
        return self._render(request, client_record, form)

    def _render(self, request, client_record, form):
        groups = campaigns.campaigns_by_moment(client_record, company_today(request.membership.organization))
        chosen = request.GET.get("show")
        if chosen not in campaigns.MOMENTS:
            chosen = campaigns.ACTIVE
        return render(
            request,
            self.template_name,
            {
                "client": client_record,
                "tabs": [
                    {"key": key, "label": MOMENT_LABELS[key], "total": len(groups[key]), "current": key == chosen}
                    for key in campaigns.MOMENTS
                ],
                "campaigns": groups[chosen],
                "empty_text": MOMENT_EMPTY[chosen],
                "form": form,
                "can_edit": has_capability(request.membership, Capability.CREATE_CONTENT),
                "can_restore": has_capability(request.membership, Capability.APPROVE_INTERNAL),
                "breadcrumbs": _trail(client_record, (_("Campaigns"), None)),
            },
        )


def _record(request, action, campaign):
    record_event(
        organization=request.membership.organization, actor=request.user, action=action, entity=campaign,
        metadata={"client_id": str(campaign.client_id)},
    )


class _CampaignView(CapabilityRequiredMixin, View):
    """Finds the campaign after the capability check; a scope miss is 404."""

    required_capability = Capability.ACCESS_INTERNAL
    with_deleted = False

    def find(self, request, pk, campaign_pk):
        try:
            return campaigns.find_campaign(request.membership, pk, campaign_pk, with_deleted=self.with_deleted)
        except NotFound:
            raise Http404("Not found.") from None


class CampaignDetailView(_CampaignView):
    """What the campaign is, its posts and the team's chat. A deleted campaign can still be read."""

    http_method_names = ["get"]
    with_deleted = True

    def get(self, request, pk, campaign_pk):
        campaign = self.find(request, pk, campaign_pk)
        moment = campaigns.moment_of(campaign, company_today(request.membership.organization))
        posts = visible_content(actor_for(request.membership)).filter(campaign_id=campaign.pk).order_by(
            "planned_for", "pk"
        )
        deleted = deleted_view(request, campaigns.campaign_messages(campaign, with_deleted=True))
        return render(request, "clients/campaign_detail.html", {
            "client": campaign.client,
            "campaign": campaign,
            "moment": moment,
            "moment_label": MOMENT_LABELS[moment],
            "posts": paged(request, posts, "posts_page"),
            "thread_messages": _thread(request, campaign, deleted["showing_deleted"]),
            "can_edit": has_capability(request.membership, Capability.CREATE_CONTENT),
            "can_restore": has_capability(request.membership, Capability.APPROVE_INTERNAL),
            "breadcrumbs": _trail(
                campaign.client,
                (_("Campaigns"), reverse("client_campaigns", args=[campaign.client_id])),
                (campaign.name, None),
            ),
            **deleted,
        })


class CampaignEditView(_CampaignView):
    required_capability = Capability.CREATE_CONTENT

    def get(self, request, pk, campaign_pk):
        campaign = self.find(request, pk, campaign_pk)
        return self._render(request, campaign, CampaignForm(instance=campaign))

    def post(self, request, pk, campaign_pk):
        campaign = self.find(request, pk, campaign_pk)
        form = CampaignForm(request.POST, instance=campaign)
        if not form.is_valid():
            return self._render(request, campaign, form)
        form.save()
        _record(request, "campaign.updated", campaign)
        messages.success(request, gettext("Campaign saved."))
        return redirect("campaign_detail", pk=pk, campaign_pk=campaign_pk)

    def _render(self, request, campaign, form):
        detail = reverse("campaign_detail", args=[campaign.client_id, campaign.pk])
        return render(request, "clients/campaign_form.html", {
            "client": campaign.client, "campaign": campaign, "form": form, "detail_url": detail,
            "breadcrumbs": _trail(
                campaign.client,
                (_("Campaigns"), reverse("client_campaigns", args=[campaign.client_id])),
                (_("Edit campaign"), None),
            ),
        })


class CampaignDeleteView(_CampaignView):
    required_capability = Capability.CREATE_CONTENT
    http_method_names = ["post"]

    def post(self, request, pk, campaign_pk):
        campaign = self.find(request, pk, campaign_pk)
        run_action(
            request, lambda: campaigns.delete_campaign(request.membership, campaign),
            "Campaign deleted. Its posts stay.",
        )
        return redirect("client_campaigns", pk=pk)


class CampaignRestoreView(_CampaignView):
    required_capability = Capability.APPROVE_INTERNAL
    http_method_names = ["post"]
    with_deleted = True

    def post(self, request, pk, campaign_pk):
        campaign = self.find(request, pk, campaign_pk)
        run_action(
            request, lambda: campaigns.restore_campaign(request.membership, campaign), "Campaign restored."
        )
        return redirect("campaign_detail", pk=pk, campaign_pk=campaign_pk)


# --- the team's chat ----------------------------------------------------------


def _thread(request, campaign, with_deleted):
    thread = list(campaigns.campaign_messages(campaign, with_deleted=with_deleted))
    for message in thread:
        args = [campaign.client_id, campaign.pk, message.pk]
        set_controls(
            message,
            mine=message.author_id == request.user.pk,
            edit_url=reverse("campaign_chat_edit", args=args),
            delete_url=reverse("campaign_chat_delete", args=args),
        )
    return thread


def _body(request):
    body = request.POST.get("body", "").strip()
    if not body or len(body) > 2000:
        messages.error(request, gettext("Write a comment of up to 2000 characters."))
        return None
    return body


def _to_chat(pk, campaign_pk):
    return redirect(reverse("campaign_detail", args=[pk, campaign_pk]) + "#campaign-chat")


class CampaignChatView(_CampaignView):
    http_method_names = ["post"]

    def post(self, request, pk, campaign_pk):
        campaign = self.find(request, pk, campaign_pk)
        body = _body(request)
        if body:
            CampaignMessage.objects.create(
                organization=campaign.organization, campaign=campaign, author=request.user, body=body
            )
            messages.success(request, gettext("Message sent."))
        return _to_chat(pk, campaign_pk)


class CampaignChatThreadView(_CampaignView):
    """The chat as a fragment, read every few seconds (POR-026)."""

    http_method_names = ["get"]
    with_deleted = True

    def get(self, request, pk, campaign_pk):
        campaign = self.find(request, pk, campaign_pk)
        showing = deleted_view(request, campaigns.campaign_messages(campaign, with_deleted=True))["showing_deleted"]
        return render(
            request, "components/chat_thread.html", {"thread_messages": _thread(request, campaign, showing)}
        )


class _OwnMessageView(_CampaignView):
    """The author's own message only: another person's is refused (403), another campaign's is not found."""

    http_method_names = ["post"]

    def post(self, request, pk, campaign_pk, message_pk):
        campaign = self.find(request, pk, campaign_pk)
        message = get_object_or_404(CampaignMessage, pk=message_pk, campaign=campaign)
        if message.author_id != request.user.pk:
            raise PermissionDenied
        self.act(request, message)
        return _to_chat(pk, campaign_pk)

    def act(self, request, message):
        raise NotImplementedError


class CampaignChatEditView(_OwnMessageView):
    def act(self, request, message):
        body = _body(request)
        if body:
            run_action(request, lambda: campaigns.update_campaign_message(message, body), "Message updated.")


class CampaignChatDeleteView(_OwnMessageView):
    def act(self, request, message):
        message.delete()
        messages.success(request, gettext("Message deleted."))
