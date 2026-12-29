"""Read side: lists and counts for screens.

Reads use the ORM directly. That is a deliberate shortcut: a list does not need
the full aggregate, and rebuilding every piece just to show a table would be
slow. Writes always go through production/application/content_service.py.

The visibility rule itself lives in production/domain/policy.py (Scope). This module
only applies it as a database filter.
"""

from django.db.models import BooleanField, Exists, ExpressionWrapper, OuterRef, Q
from django.utils.translation import gettext

from .domain.content import UNDO_COMMENT, ApprovalDecision, ApprovalMethod, ApprovalStage
from .domain.policy import Scope
from .domain.states import ContentState
from .models import Approval, Comment, CommentKind, ContentItem

# The stages where the current version is the client's to read (POR-029). In the others the team is working on it.
CLIENT_READS = (
    ContentState.CLIENT_REVIEW.value, ContentState.APPROVED.value, ContentState.SCHEDULED.value,
    ContentState.PUBLISHED.value, ContentState.FAILED.value,
)


def visible_content(actor):
    return Scope.of(actor).filter_queryset(ContentItem.objects.all())


def client_posts(actor):
    """The posts a client person or a link visitor may open (POR-029, D-189): the ones the client can read now, the
    ones they decided on before, and the ones with a message for them. A post the team has not sent is not found.
    """
    decided = Approval.objects.filter(content=OuterRef("pk"), stage=ApprovalStage.CLIENT.value)
    talked = Comment.objects.filter(content=OuterRef("pk"), kind=CommentKind.CHAT)
    return visible_content(actor).filter(Q(state__in=CLIENT_READS) | Exists(decided) | Exists(talked))


def version_for_client(content):
    """The version the client may read: the current one while it is with them, otherwise the last one they decided on.
    None when there is none yet. A version the team is still working on is never shown (POR-029)."""
    if content.state in CLIENT_READS:
        return content.versions.order_by("-number").first()
    last = Approval.objects.filter(content=content, stage=ApprovalStage.CLIENT.value).order_by("-created_at").first()
    return last.version if last else None


def title_for_client(content):
    """The title the client may read, on a page or in a message (POR-029): never the working title of a new version."""
    if content.state in CLIENT_READS:
        return content.title
    version = version_for_client(content)
    return (version.title or content.title) if version else gettext("Post in progress")


def recorded_by_team():
    """An expression for Approval rows: True for a client decision the team recorded by hand or removed. Its comment is
    the team's internal reason, so it is never shown to the client."""
    removed = Q(decision=ApprovalDecision.APPROVAL_REMOVED.value) & ~Q(comment=UNDO_COMMENT)
    return ExpressionWrapper(Q(method=ApprovalMethod.MANUAL.value) | removed, output_field=BooleanField())


def client_approval_progress(content, user_id=None):
    """How many people on the client's side approved the current version, and how many are needed.

    Returns None when the client has no rule to show (archived or missing). `mine` is True when the
    person asking already approved this version (PRO-007).
    """
    from .adapters.django_repository import DjangoContentRepository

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


def accounts_still_in_use(content):
    """The accounts of a post that its client still uses, for a copy of it (PRO-061)."""
    in_use = {str(account.pk) for account in content.client.network_handles.all() if account.enabled}
    kept = {code: [item for item in chosen if item in in_use] for code, chosen in content.network_accounts.items()}
    return {code: chosen for code, chosen in kept.items() if chosen}
