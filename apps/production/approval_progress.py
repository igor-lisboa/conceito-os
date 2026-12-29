"""What the team sees about the client's approval of the current version (DLV-035, PRO-044, PRO-045).

Team only: the portal shows counts (POR-011). The approval rules are in domain/content.py; this module only reads.
"""

from collections import OrderedDict

from django.db.models import OuterRef, Subquery
from django.utils.translation import gettext

from .board import client_approver_choices
from .domain.content import ApprovalDecision, ApprovalMethod, ApprovalStage, ClientApprovalPolicy
from .domain.states import ContentState
from .models import Approval, ApprovalView, ContentVersion
from .post_views import people_who_saw


def _name(user):
    return user.email if user else ""


def add_card_facts(items, approvers_by_client):
    """What the client's side is waiting for, on each board card (PRO-053): "1 of 2 approved" while the post is with the
    client, and the latest request for changes while it is in adjustment. One query for all the cards."""
    waiting = {item.pk: item for item in items if item.state == ContentState.CLIENT_REVIEW.value}
    changed = {item.pk: item for item in items if item.state == ContentState.CHANGES_REQUESTED.value}
    newest = ContentVersion.objects.filter(content=OuterRef("content")).order_by("-number").values("pk")[:1]
    rows = Approval.objects.filter(
        content__in=[*waiting, *changed], stage=ApprovalStage.CLIENT.value,
    ).annotate(newest=Subquery(newest)).order_by("created_at", "id")
    approvers = {pk: set() for pk in waiting}
    for row in rows:
        if row.content_id in changed:
            if row.decision == ApprovalDecision.CHANGES_REQUESTED.value:
                changed[row.content_id].adjustment_message = row.comment
        elif row.version_id == row.newest:
            if row.decision == ApprovalDecision.APPROVAL_REMOVED.value:
                approvers[row.content_id] = set()
            elif row.decision == ApprovalDecision.APPROVED.value:
                approvers[row.content_id].add(row.actor_id or row.pk)
    for item in waiting.values():
        policy = ClientApprovalPolicy(
            mode=item.client.approval_mode, minimum=item.client.approval_minimum,
            contacts=len(approvers_by_client[item.client_id]),
        )
        item.approval_count = {"approved": len(approvers[item.pk]), "needed": policy.approvals_needed()}


def team_progress(content, state):
    """The approval picture of a piece's current version, or None when the client has no rule.

    `content` is the piece's row; `state` its technical state. Approvals removed by the team stop counting
    (PRO-024); the history of them is kept and not shown here.
    """
    from .adapters.django_repository import DjangoContentRepository

    policy = DjangoContentRepository().client_approval_policy(content.organization_id, content.client_id)
    if policy is None:
        return None
    latest = content.versions.order_by("-number").first()
    if latest is None:
        return None

    rows = Approval.objects.filter(
        content=content, version=latest, stage=ApprovalStage.CLIENT.value,
    ).select_related("actor", "recorded_by").order_by("created_at", "id")

    approvers = OrderedDict()
    changes = []
    for row in rows:
        if row.decision == ApprovalDecision.APPROVAL_REMOVED.value:
            approvers = OrderedDict()
        elif row.decision == ApprovalDecision.APPROVED.value and (row.actor_id or row.approval_link_id):
            # An approval through the link has no account: the typed name says who gave it (POR-016).
            approvers[row.actor_id or row.pk] = {
                "who": _name(row.actor) or row.typed_name,
                "method": gettext(ApprovalMethod(row.method).label),
                "manual": row.method == ApprovalMethod.MANUAL.value,
                "recorded_by": _name(row.recorded_by),
                "reason": row.comment,
                "at": row.created_at,
            }
        elif row.decision == ApprovalDecision.CHANGES_REQUESTED.value:
            changes.append({
                "who": _name(row.actor) or row.typed_name or _name(row.recorded_by),
                "method": gettext(ApprovalMethod(row.method).label),
                "comment": row.comment,
                "at": row.created_at,
            })

    views = ApprovalView.objects.filter(content=content, version=latest).select_related("viewer").order_by(
        "created_at", "id"
    )

    people = client_approver_choices(content.organization_id, content.client_id)
    pending = [email for pk, email in people if pk not in approvers]

    approved = len(approvers)
    needed = policy.approvals_needed()
    return {
        "approved": approved,
        "needed": needed,
        "approvers": list(approvers.values()),
        "changes": changes,
        "seen": people_who_saw(views),
        "pending": pending,
        "people": people,
        "waiting": state == "client_review",
        "rule_met": approved >= needed,
    }
