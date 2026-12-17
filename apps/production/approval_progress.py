"""What the team sees about the client's approval of the current version (DLV-035, PRO-044, PRO-045).

Team only: the portal shows counts (POR-011). The approval rules are in domain/content.py; this module only reads.
"""

from collections import OrderedDict

from .board import client_approver_choices
from .domain.content import ApprovalDecision, ApprovalMethod, ApprovalStage
from .models import Approval, ApprovalView


def _name(user):
    return user.email if user else ""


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
        elif row.decision == ApprovalDecision.APPROVED.value and row.actor_id:
            approvers[row.actor_id] = {
                "who": _name(row.actor),
                "method": ApprovalMethod(row.method).label,
                "manual": row.method == ApprovalMethod.MANUAL.value,
                "recorded_by": _name(row.recorded_by),
                "reason": row.comment,
                "at": row.created_at,
            }
        elif row.decision == ApprovalDecision.CHANGES_REQUESTED.value:
            changes.append({
                "who": _name(row.actor) or _name(row.recorded_by),
                "method": ApprovalMethod(row.method).label,
                "comment": row.comment,
                "at": row.created_at,
            })

    seen = OrderedDict()
    views = ApprovalView.objects.filter(content=content, version=latest).select_related("viewer").order_by(
        "created_at", "id"
    )
    for view in views:
        entry = seen.setdefault(view.viewer_id, {"who": _name(view.viewer), "first": view.created_at})
        entry["last"] = view.created_at

    people = client_approver_choices(content.organization_id, content.client_id)
    pending = [email for pk, email in people if pk not in approvers]

    approved = len(approvers)
    needed = policy.approvals_needed()
    return {
        "approved": approved,
        "needed": needed,
        "approvers": list(approvers.values()),
        "changes": changes,
        "seen": list(seen.values()),
        "pending": pending,
        "people": people,
        "waiting": state == "client_review",
        "rule_met": approved >= needed,
    }
