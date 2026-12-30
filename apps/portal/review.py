"""The review page's data, for a signed-in client person and for an approval link (DLV-042, DLV-043, POR-013, POR-028).

Both visitors get the same list, built from the same actor rules. A post shows what POR-012 allows, and
nothing internal. A decision goes through the content service, so the same rules apply on both sides.
"""

from dataclasses import dataclass, field
from types import SimpleNamespace

from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext

from apps.accounts.roles import Role
from apps.core.actor import Actor
from apps.core.choices import translated_choices
from apps.core.pagination import PAGE_SIZE
from apps.core.timezones import company_today, company_zone
from apps.production.comments import add_chat_message, mark_post_messages
from apps.production.composition import build_content_service
from apps.production.domain.content import (
    UNDO_WINDOW,
    ApprovalDecision,
    ApprovalStage,
    Network,
    is_own_approval,
    last_client_decision,
)
from apps.production.domain.states import ContentState
from apps.production.models import Comment, CommentKind, ContentItem
from apps.production.post_views import record_views
from apps.production.queries import visible_content

TAB_WAITING = "waiting"
TAB_APPROVED = "approved"
VIEW_LIST = "list"
VIEW_CALENDAR = "calendar"

APPROVED_STATES = (ContentState.APPROVED.value, ContentState.SCHEDULED.value, ContentState.PUBLISHED.value)


def link_actor(link):
    """The actor of a visitor with an approval link: one client, no account (POR-018, PRM-013)."""
    return Actor(
        user_id=None,
        organization_id=link.organization_id,
        role=Role.CLIENT.value,
        sees_all_clients=False,
        sees_only_assigned=False,
        client_ids=frozenset({link.client_id}),
    )


def friendly_day(day, today):
    """"Today", "Tomorrow, Thu 17 Dec" or "Thu 17 Dec" (screen format, PROPOSAL). N/D when the post has no date."""
    if day is None:
        return gettext("N/D")
    if day == today:
        return gettext("Today")
    if day.toordinal() == today.toordinal() + 1:
        return f"{gettext('Tomorrow')}, {date_format(day, 'D d M')}"
    return date_format(day, "D d M")


@dataclass
class ReviewPage:
    tab: str
    view: str
    network: str
    waiting_count: int
    items: list
    groups: list
    networks: list
    listing: object = None  # the page of posts shown (paged in the database, PAGE_SIZE a page)
    failed: dict = field(default_factory=dict)
    general_chats: list = field(default_factory=list)


def _latest(item):
    versions = list(item.versions.all())
    return max(versions, key=lambda version: version.number) if versions else None


def undo_available(item, user_id):
    """Can this signed-in client person undo her own approval of this post right now (D-126, D-142)?

    Link visitors never can (D-142, answer 11B), so the caller passes no user id for them."""
    if user_id is None:
        return False
    version = _latest(item)
    if version is None or item.state not in (ContentState.CLIENT_REVIEW.value, ContentState.APPROVED.value):
        return False
    approvals = [
        SimpleNamespace(
            stage=ApprovalStage(row.stage),
            decision=ApprovalDecision(row.decision),
            version_number=row.version.number,
            actor_user_id=row.actor_id,
            method=row.method,
            evidence=None,
            decided_at=row.created_at,
        )
        for row in item.approvals.all()
    ]
    mine = last_client_decision(approvals, version.number)
    if mine is None or mine.decision != ApprovalDecision.APPROVED:
        return False
    if not is_own_approval(mine, actor_user_id=user_id):
        return False
    if timezone.now() - mine.decided_at > UNDO_WINDOW:
        return False
    # The same count as the domain: only one person may have approved (the removal resets the count).
    counting = set()
    for index, approval in enumerate(approvals):
        if approval.stage != ApprovalStage.CLIENT or approval.version_number != version.number:
            continue
        if approval.decision == ApprovalDecision.APPROVAL_REMOVED:
            counting = set()
        elif approval.decision == ApprovalDecision.APPROVED and approval.actor_user_id is not None:
            counting.add(approval.actor_user_id)
        elif approval.decision == ApprovalDecision.APPROVED and approval.method == "link":
            counting.add(("link", index))
    return len(counting) <= 1


def approved_by(item, user_id):
    """Did this signed-in person already approve the version that is waiting for more approvals (PRO-007)?"""
    version = _latest(item)
    if user_id is None or version is None or item.state != ContentState.CLIENT_REVIEW.value:
        return False
    approved = False
    for row in sorted(item.approvals.all(), key=lambda row: row.created_at):
        if row.stage != ApprovalStage.CLIENT.value or row.version_id != version.pk:
            continue
        if row.decision == ApprovalDecision.APPROVAL_REMOVED.value:
            approved = False
        elif row.decision == ApprovalDecision.APPROVED.value and row.actor_id == user_id:
            approved = True
    return approved


def client_state(item):
    """Where the post is, in the client's words. While the team works on it, only that (POR-029)."""
    if item.state == ContentState.CLIENT_REVIEW.value:
        return gettext("Waiting for your approval")
    if item.state in APPROVED_STATES:
        return item.get_state_display()
    return gettext("In production")


def undo(actor, content_id):
    """Undo the signed-in person's own approval within the undo time (D-126, D-142). The domain checks the rule."""
    return build_content_service().undo_client_approval(actor, content_id)


def review_page(actor, organization, *, tab=TAB_WAITING, view=VIEW_LIST, network="", failed=None, viewer=None,
                undo_user_id=None, page_number=1):
    """The review page data for this visitor (POR-013). Unknown tab, view or network fall back to the default.

    `undo_user_id` is the signed-in person's id; only she can undo her own approval (D-126, D-142)."""
    tab = tab if tab in (TAB_WAITING, TAB_APPROVED) else TAB_WAITING
    view = view if view in (VIEW_LIST, VIEW_CALENDAR) else VIEW_LIST
    networks_offered = {value for value, _label in translated_choices(Network)}
    network = network if network in networks_offered else ""

    chat = Prefetch(
        "comments",
        queryset=Comment.objects.filter(kind=CommentKind.CHAT).select_related("author").order_by("created_at", "id"),
        to_attr="chat_messages",
    )
    visible = visible_content(actor).select_related("client").prefetch_related(
        "versions", "networks", "client__network_handles", "approvals__version", chat,
    )
    waiting_count = visible.filter(state=ContentState.CLIENT_REVIEW.value).count()
    states = [ContentState.CLIENT_REVIEW.value] if tab == TAB_WAITING else list(APPROVED_STATES)
    queryset = visible.filter(state__in=states)
    if network:
        queryset = queryset.filter(networks__network=network).distinct()

    # Long lists are paged in the database; the calendar groups the posts of the page shown (a day can continue
    # on the next page, where its heading repeats).
    listing = Paginator(queryset.order_by("planned_for", "created_at", "id"), PAGE_SIZE).get_page(page_number)
    zone = company_zone(organization)
    today = company_today(organization)
    items = []
    for item in listing.object_list:
        item.latest = _latest(item)
        item.thread = mark_post_messages(item.chat_messages, viewer, item) if viewer is not None else item.chat_messages
        when = item.planned_for.astimezone(zone).date() if item.planned_for else None
        item.day = when
        item.day_label = friendly_day(when, today)
        item.undo_available = undo_available(item, undo_user_id)
        item.approved_by_me = approved_by(item, undo_user_id)
        item.client_state = client_state(item)
        items.append(item)

    groups = []
    if view == VIEW_CALENDAR:
        for item in items:
            if groups and groups[-1][0] == item.day_label:
                groups[-1][1].append(item)
            else:
                groups.append((item.day_label, [item]))

    # The network chips list the networks of the posts this visitor may see in the current tab.
    in_use = set(visible.filter(state__in=states).values_list("networks__network", flat=True))
    networks = [
        {"value": value, "label": label, "active": value == network}
        for value, label in translated_choices(Network)
        if value in in_use
    ]
    failed = dict(failed or {})
    failed["shown_on_the_post"] = any(str(item.pk) == failed.get("id") for item in items)
    return ReviewPage(
        tab=tab, view=view, network=network, waiting_count=waiting_count,
        items=items, groups=groups, networks=networks, listing=listing, failed=failed,
        general_chats=general_chats(actor, organization, viewer),
    )


def general_chats(actor, organization, viewer=None):
    """One general chat per client this visitor can see (POR-024), with its messages."""
    from apps.portal.general_chat import client_chats_for, general_messages, mark_general_messages

    chats = []
    for client in client_chats_for(actor, organization).order_by("name"):
        thread = list(general_messages(client))
        if viewer is not None:
            thread = mark_general_messages(thread, viewer, "portal")
        chats.append({"client": client, "messages": thread})
    return chats


def decide(actor, content_id, *, approve, comment, author=None, link=None, typed_name="", ip_address="",
           user_agent=""):
    """Record one decision. `link` is given only for a decision through an approval link, with the typed name,
    address and browser of that visit (POR-016, POR-017). `author` is the signed-in person, if any.

    A request for changes also posts its message to the post chat (G-11, POR-014). Both happen or neither does.
    Raises DomainError with the rule that refused it (the page shows it translated and keeps what was typed).
    """
    evidence = None
    if link is not None:
        evidence = {
            "approval_link_id": link.pk,
            "typed_name": typed_name.strip(),
            "ip_address": ip_address,
            "user_agent": user_agent,
        }
    with transaction.atomic():
        # Whoever decides has seen the post, also when the page's script did not say so (POR-027).
        record_views(actor, [content_id], link=link, typed_name=typed_name)
        result = build_content_service().decide_client(
            actor, content_id, approve=approve, comment=comment, evidence=evidence,
        )
        if not approve and comment.strip():
            add_chat_message(
                ContentItem.objects.get(pk=content_id), comment,
                author=author, typed_name=typed_name, approval_link=link,
            )
    return result
