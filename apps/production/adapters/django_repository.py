"""Django adapter for the ContentRepository port.

Translates between the Content aggregate (domain) and the ContentItem /
ContentVersion / Approval tables (persistence).

Versions and approvals are append-only in the domain, so saving only inserts
the rows that are new. That keeps the adapter small and easy to reason about.
"""

from django.core.exceptions import ValidationError

from apps.accounts.models import Membership
from apps.accounts.roles import Role
from apps.clients.models import Campaign, Client, ClientAccess, ClientNetworkHandle
from apps.production.board import column_id_for

from ..domain.board import ColumnKind, ColumnRef
from ..domain.content import (
    Approval,
    ApprovalDecision,
    ApprovalStage,
    ClientApprovalPolicy,
    Content,
    ContentFormat,
    Network,
    Version,
    VersionData,
)
from ..domain.states import ContentState
from ..models import Approval as ApprovalRow
from ..models import ApprovalView, BoardColumn, ContentItem, ContentNetwork, ContentVersion, account_handles


class DjangoContentRepository:
    def mark_deleted(self, organization_id, content_id, *, when, deleted_by_user_id=None):
        ContentItem.objects.filter(organization_id=organization_id, pk=content_id).update(
            deleted_at=when, deleted_by_id=deleted_by_user_id,
        )

    def restore(self, organization_id, content_id):
        """Make a deleted post live again (D-137). Returns False when no deleted post has this id."""
        return bool(
            ContentItem.all_objects.filter(
                organization_id=organization_id, pk=content_id, deleted_at__isnull=False,
            ).update(deleted_at=None, deleted_by_id=None)
        )

    def get(self, organization_id, content_id, *, include_deleted=False):
        manager = ContentItem.all_objects if include_deleted else ContentItem.objects
        row = (
            manager.filter(organization_id=organization_id, pk=content_id)
            .prefetch_related("versions", "approvals__version", "networks", "assignees")
            .first()
        )
        return _to_domain(row) if row else None

    def save(self, content):
        if content.id is None:
            row = ContentItem(organization_id=content.organization_id)
        else:
            row = ContentItem.objects.get(pk=content.id)
        previous_state = row.state

        row.client_id = content.client_id
        row.campaign_id = content.campaign_id
        row.title = content.title
        row.content_format = content.content_format.value
        row.network_formats = content.network_formats
        row.network_accounts = content.network_accounts
        row.card_text = content.card_text
        row.art_reference = content.art_reference
        row.state = content.state.value
        # The column: a drop sets it (DLV-034); otherwise it follows the state (DLV-030), and moves between
        # work states keep it. An Unset card keeps Unset until its state changes.
        if content.id is None:
            row.column_id = column_id_for(content.organization_id, content.state)
        elif content.column_id != row.column_id:
            row.column_id = content.column_id
        elif previous_state != content.state.value:
            row.column_id = column_id_for(content.organization_id, content.state, row.column_id)
        row.client_approval_required = content.client_approval_required
        row.planned_for = content.planned_for
        row.scheduled_for = content.scheduled_for
        row.published_at = content.published_at
        row.published_url = content.published_url
        row.published_links = content.published_links
        row.publish_method = content.publish_method
        row.failure_reason = content.failure_reason
        row.save()
        content.id = row.id

        self._save_networks(row, content)
        row.assignees.set(content.assignee_ids)
        self._insert_new_versions(row, content)
        self._insert_new_approvals(row, content)

    def client_approval_rule(self, organization_id, client_id):
        # Archived clients are treated as missing: no new content for them.
        return (
            Client.objects.filter(organization_id=organization_id, pk=client_id, archived_at__isnull=True)
            .values_list("client_approval_required", flat=True)
            .first()
        )

    def client_approval_policy(self, organization_id, client_id):
        client = (
            Client.objects.filter(organization_id=organization_id, pk=client_id, archived_at__isnull=True)
            .values("approval_mode", "approval_minimum")
            .first()
        )
        if client is None:
            return None
        # People with the end-client role and access to this brand; soft-removed people do not count.
        contacts = (
            ClientAccess.objects.filter(
                organization_id=organization_id,
                client_id=client_id,
                membership__role=Role.CLIENT.value,
                membership__deleted_at__isnull=True,
            )
            .values("membership_id")
            .distinct()
            .count()
        )
        return ClientApprovalPolicy(mode=client["approval_mode"], minimum=client["approval_minimum"], contacts=contacts)

    def client_accounts(self, organization_id, client_id):
        accounts = {}
        rows = ClientNetworkHandle.objects.filter(organization_id=organization_id, client_id=client_id, enabled=True)
        for row in rows:
            accounts.setdefault(row.network, []).append(str(row.pk))
        return accounts

    def campaign_belongs_to_client(self, organization_id, client_id, campaign_id):
        return Campaign.objects.filter(
            organization_id=organization_id, client_id=client_id, pk=campaign_id
        ).exists()

    def is_internal_member(self, organization_id, user_id):
        return (
            Membership.objects.filter(organization_id=organization_id, user_id=user_id)
            .exclude(role=Role.CLIENT.value)
            .exists()
        )

    def record_view(self, organization_id, content_id, viewer_user_id):
        row = ContentItem.objects.get(organization_id=organization_id, pk=content_id)
        latest = row.versions.order_by("-number").first()
        if latest is None:
            return
        ApprovalView.objects.create(
            organization_id=organization_id, content=row, version=latest, viewer_id=viewer_user_id,
        )

    def board_column(self, organization_id, column_id):
        try:
            row = BoardColumn.objects.filter(organization_id=organization_id, pk=column_id).first()
        except (ValueError, ValidationError):
            return None
        if row is None:
            return None
        return ColumnRef(
            id=row.pk,
            name=row.name or row.standard_key,
            kind=ColumnKind(row.kind),
            archived=row.archived_at is not None,
        )

    def client_people(self, organization_id, client_id):
        user_ids = (
            ClientAccess.objects.filter(
                organization_id=organization_id,
                client_id=client_id,
                membership__role=Role.CLIENT.value,
                membership__deleted_at__isnull=True,
            )
            .values_list("membership__user_id", flat=True)
            .distinct()
        )
        return {str(user_id): user_id for user_id in user_ids}

    def _save_networks(self, row, content):
        wanted = {network.value for network in content.networks}
        row.networks.exclude(network__in=wanted).delete()
        present = set(row.networks.values_list("network", flat=True))
        for network in sorted(wanted - present):
            ContentNetwork.objects.create(organization_id=content.organization_id, content=row, network=network)

    def _insert_new_versions(self, row, content):
        already_saved = row.versions.count()
        for version in content.versions[already_saved:]:
            ContentVersion.objects.create(
                organization_id=content.organization_id,
                content=row,
                number=version.number,
                caption=version.data.caption,
                cta=version.data.cta,
                script=version.data.script,
                media_url=version.data.media_url,
                title=version.data.title,
                content_format=version.data.content_format,
                network_formats=version.data.network_formats,
                network_accounts=version.data.network_accounts or {},
                account_handles=account_handles(version.data.network_accounts, row.client),
                networks=",".join(version.data.networks),
                created_by_id=version.created_by_user_id,
            )

    def _insert_new_approvals(self, row, content):
        already_saved = row.approvals.count()
        for approval in content.approvals[already_saved:]:
            ApprovalRow.objects.create(
                organization_id=content.organization_id,
                content=row,
                version=row.versions.get(number=approval.version_number),
                stage=approval.stage.value,
                decision=approval.decision.value,
                comment=approval.comment,
                actor_id=approval.actor_user_id,
                method=approval.method,
                recorded_by_id=approval.recorded_by_user_id,
                **_link_evidence_fields(approval.evidence),
            )


def _link_evidence_fields(evidence):
    """The columns of a link decision's evidence (POR-017); empty for every other decision."""
    if not evidence:
        return {}
    return {
        "approval_link_id": evidence.get("approval_link_id"),
        "typed_name": evidence.get("typed_name", "")[:160],
        "ip_address": evidence.get("ip_address", "")[:45],
        "user_agent": evidence.get("user_agent", "")[:300],
    }


def _evidence_of(approval):
    if approval.approval_link_id is None:
        return None
    return {
        "approval_link_id": approval.approval_link_id,
        "typed_name": approval.typed_name,
        "ip_address": approval.ip_address,
        "user_agent": approval.user_agent,
    }


def _to_domain(row):
    return Content(
        id=row.id,
        organization_id=row.organization_id,
        client_id=row.client_id,
        assignee_ids=sorted(user.pk for user in row.assignees.all()),
        campaign_id=row.campaign_id,
        title=row.title,
        networks=[Network(network.network) for network in row.networks.all()],
        content_format=ContentFormat(row.content_format),
        network_formats=row.formats_by_network,
        network_accounts=row.network_accounts,
        card_text=row.card_text,
        art_reference=row.art_reference,
        client_approval_required=row.client_approval_required,
        state=ContentState(row.state),
        versions=[
            Version(
                number=version.number,
                data=VersionData(
                    caption=version.caption,
                    cta=version.cta,
                    script=version.script,
                    media_url=version.media_url,
                    title=version.title,
                    content_format=version.content_format,
                    networks=tuple(filter(None, version.networks.split(","))),
                    network_formats=version.formats_by_network,
                    network_accounts=version.network_accounts,
                ),
                created_by_user_id=version.created_by_id,
            )
            for version in row.versions.all()
        ],
        approvals=[
            Approval(
                version_number=approval.version.number,
                stage=ApprovalStage(approval.stage),
                decision=ApprovalDecision(approval.decision),
                comment=approval.comment,
                actor_user_id=approval.actor_id,
                method=approval.method,
                recorded_by_user_id=approval.recorded_by_id,
                evidence=_evidence_of(approval),
                decided_at=approval.created_at,
            )
            for approval in row.approvals.all()
        ],
        column_id=row.column_id,
        planned_for=row.planned_for,
        scheduled_for=row.scheduled_for,
        published_at=row.published_at,
        published_url=row.published_url,
        published_links=row.published_links,
        publish_method=row.publish_method,
        failure_reason=row.failure_reason,
    )
