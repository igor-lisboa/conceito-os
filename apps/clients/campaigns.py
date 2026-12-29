"""Campaigns of a client: their moment, which ones can be chosen, and the team's chat about them (CAL-001, D-169).

A campaign's moment comes from its dates and today's date in the company's time zone; it is never stored:
active (no end, or an end today or later), upcoming (starts later), past (ended) or deleted (a soft delete).
"""

from django.db.models import Q
from django.utils import timezone

from apps.accounts.permissions import Capability, require_capability
from apps.core.audit import record_event
from apps.core.chat import require_editable
from apps.core.exceptions import NotFound
from apps.core.timezones import company_today

from .models import Campaign, CampaignMessage
from .queries import visible_clients

ACTIVE, UPCOMING, PAST, DELETED = "active", "upcoming", "past", "deleted"
MOMENTS = (ACTIVE, UPCOMING, PAST, DELETED)


def moment_of(campaign, today):
    if campaign.deleted_at is not None:
        return DELETED
    if campaign.ends_on is not None and campaign.ends_on < today:
        return PAST
    if campaign.starts_on is not None and campaign.starts_on > today:
        return UPCOMING
    return ACTIVE


def campaigns_by_moment(client, today):
    """Every campaign of one client, grouped, the nearest date first (the most recent first for past ones)."""
    groups = {moment: [] for moment in MOMENTS}
    for campaign in Campaign.all_objects.filter(client=client).order_by("name"):
        campaign.moment = moment_of(campaign, today)
        groups[campaign.moment].append(campaign)
    groups[UPCOMING].sort(key=lambda campaign: campaign.starts_on)
    groups[PAST].sort(key=lambda campaign: campaign.ends_on, reverse=True)
    groups[DELETED].sort(key=lambda campaign: campaign.deleted_at, reverse=True)
    return groups


def selectable_campaigns(membership, *, keep=None):
    """What a campaign list offers: visible clients' campaigns that are not deleted and have not ended (D-169).

    `keep` is the campaign a post already has: it stays in that post's list, so saving the post does not lose it.
    """
    today = company_today(membership.organization)
    open_ones = Q(deleted_at__isnull=True) & (Q(ends_on__isnull=True) | Q(ends_on__gte=today))
    if keep is not None:
        open_ones |= Q(pk=keep)
    return Campaign.all_objects.filter(
        open_ones, organization=membership.organization, client__in=visible_clients(membership)
    ).order_by("name")


def find_campaign(membership, client_pk, campaign_pk, *, with_deleted=False):
    """One campaign of a client the person can see. Anything else is "not found" (SEC-017)."""
    rows = Campaign.all_objects if with_deleted else Campaign.objects
    campaign = rows.filter(
        organization=membership.organization, client__in=visible_clients(membership),
        client_id=client_pk, pk=campaign_pk,
    ).select_related("client").first()
    if campaign is None:
        raise NotFound("Campaign not found.")
    return campaign


def delete_campaign(membership, campaign):
    """Hide the campaign (DAT-007). Its posts keep it; it leaves every list of choices."""
    require_capability(membership, Capability.CREATE_CONTENT)
    campaign.deleted_at = timezone.now()
    campaign.deleted_by = membership.user
    campaign.save(update_fields=["deleted_at", "deleted_by"])
    _audit(membership, "campaign.deleted", campaign)


def restore_campaign(membership, campaign):
    require_capability(membership, Capability.APPROVE_INTERNAL)
    campaign.deleted_at = None
    campaign.deleted_by = None
    campaign.save(update_fields=["deleted_at", "deleted_by"])
    _audit(membership, "campaign.restored", campaign)


def _audit(membership, action, campaign):
    record_event(
        organization=membership.organization, actor=membership.user, action=action, entity=campaign,
        metadata={"client_id": str(campaign.client_id)},
    )


def campaign_messages(campaign, *, with_deleted=False):
    rows = CampaignMessage.all_objects if with_deleted else CampaignMessage.objects
    return rows.filter(campaign=campaign).select_related("author").order_by("created_at", "id")


def update_campaign_message(message, body):
    require_editable(message)
    message.body = body.strip()
    message.edited_at = timezone.now()
    message.save(update_fields=["body", "edited_at"])
