"""Who saw a post (POR-027, PRO-045): each time a client person reads the current version, one row.

A signed-in person is known by their account. A visitor of the approval link has no account, so the link and the
name they typed are kept; without a name they show as someone with the link. Rows are never changed (DAT-015), and a
view is never an approval.
"""

from collections import OrderedDict
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db.models import OuterRef, Subquery
from django.utils import timezone
from django.utils.translation import gettext

from .models import ApprovalView, ContentVersion
from .queries import CLIENT_READS, visible_content

# Reading the same version again within this time is the same visit (Claude's call, D-177).
SAME_VISIT = timedelta(minutes=5)
MAX_POSTS = 50  # more than one review page can show
NAME_LENGTH = ApprovalView._meta.get_field("typed_name").max_length


def record_views(actor, content_ids, *, link=None, typed_name=""):
    """Record that this visitor saw the current version of these posts. Posts that are not with the client now are
    ignored: nobody can have seen a version the team is still working on (POR-029)."""
    typed_name = typed_name.strip()[:NAME_LENGTH] if link else ""
    newest = ContentVersion.objects.filter(content=OuterRef("pk")).order_by("-number").values("pk")[:1]
    try:
        posts = visible_content(actor).filter(
            pk__in=list(content_ids)[:MAX_POSTS], state__in=CLIENT_READS,
        ).annotate(version=Subquery(newest))
        found = {post.pk: post.version for post in posts if post.version}
    except (ValueError, ValidationError):  # an identifier that is not one
        return 0
    already = set(ApprovalView.objects.filter(
        version__in=found.values(), viewer_id=actor.user_id, approval_link=link, typed_name=typed_name,
        created_at__gte=timezone.now() - SAME_VISIT,
    ).values_list("version_id", flat=True))
    rows = [
        ApprovalView(
            organization_id=actor.organization_id, content_id=content_id, version_id=version_id,
            viewer_id=actor.user_id, approval_link=link, typed_name=typed_name,
        )
        for content_id, version_id in found.items() if version_id not in already
    ]
    ApprovalView.objects.bulk_create(rows)
    return len(rows)


def viewer_name(view):
    if view.viewer_id:
        return view.viewer.email
    if view.approval_link_id:
        return view.typed_name or gettext("Someone with the approval link")
    return gettext("N/D")  # the account no longer exists


def people_who_saw(views):
    """First and last time of each person, in the order they first saw it. `views` are in time order."""
    seen = OrderedDict()
    for view in views:
        key = view.viewer_id or (view.approval_link_id, view.typed_name.casefold())
        entry = seen.setdefault(key, {
            "who": viewer_name(view), "first": view.created_at, "via_link": bool(view.approval_link_id),
        })
        entry["last"] = view.created_at
    return list(seen.values())


def seen_counts(content_ids):
    """{post: number of people who saw its current version}, in one query, for the board cards."""
    newest = ContentVersion.objects.filter(content=OuterRef("content")).order_by("-number").values("pk")[:1]
    views = ApprovalView.objects.filter(content__in=content_ids, version=Subquery(newest))
    people = {}
    for content_id, viewer_id, link_id, name in views.values_list(
        "content_id", "viewer_id", "approval_link_id", "typed_name"
    ):
        people.setdefault(content_id, set()).add(viewer_id or (link_id, name.casefold()))
    return {content_id: len(who) for content_id, who in people.items()}
