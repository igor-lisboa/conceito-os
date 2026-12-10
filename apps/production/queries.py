"""Read side: lists and counts for screens.

Reads use the ORM directly. That is a deliberate shortcut: a list does not need
the full aggregate, and rebuilding every piece just to show a table would be
slow. Writes always go through production/application/content_service.py.

The visibility rule itself lives in production/domain/policy.py (Scope). This module
only applies it as a database filter.
"""

from .domain.policy import Scope
from .models import ContentItem


def visible_content(actor):
    return Scope.of(actor).filter_queryset(ContentItem.objects.all())


def client_approval_progress(content, user_id=None):
    """How many people on the client's side approved the current version, and how many are needed.

    Returns None when the client has no rule to show (archived or missing). `mine` is True when the
    person asking already approved this version (PRO-007).
    """
    from .adapters.django_repository import DjangoContentRepository
    from .domain.content import ApprovalDecision, ApprovalStage
    from .models import Approval

    policy = DjangoContentRepository().client_approval_policy(content.organization_id, content.client_id)
    if policy is None:
        return None
    latest = content.versions.order_by("-number").first()
    if latest is None:
        return None
    # Approvals removed by the team stop counting (PRO-024); the history keeps them.
    rows = Approval.objects.filter(
        content=content, version=latest, stage=ApprovalStage.CLIENT.value,
    ).exclude(actor_id=None).order_by("created_at").values_list("decision", "actor_id")
    approver_ids = set()
    for decision, actor_id in rows:
        if decision == ApprovalDecision.APPROVAL_REMOVED.value:
            approver_ids = set()
        elif decision == ApprovalDecision.APPROVED.value:
            approver_ids.add(actor_id)
    return {
        "approved": len(approver_ids),
        "needed": policy.approvals_needed(),
        "mine": user_id is not None and user_id in approver_ids,
    }
