"""Comments on a piece, and the people they mention (TD-29, PRO-004, NTF-006, D-31, D-30).

A mention is an email address written after @ in the comment, for example
"@ana@agencia.com.br". Only members who can see the piece are notified (D-31): a mention
never tells someone about a piece they cannot open. An address that is not a member is ignored.
"""

import re

from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Membership
from apps.accounts.permissions import Capability, has_capability
from apps.accounts.roles import Role
from apps.core.actors import actor_for
from apps.core.chat import require_editable, set_controls
from apps.notifications.adapters import DjangoNotifier

from .models import Comment, CommentKind
from .queries import title_for_client, visible_content

MENTION = re.compile(r"@([\w.+-]+@[\w-]+(?:\.[\w-]+)+)")


def mentioned_emails(body):
    return {match.lower() for match in MENTION.findall(body or "")}


def _members_who_can_see(content, emails):
    """Internal members with one of these emails who may open this piece (D-31).

    Internal only: a client-role member may have access to the brand, but internal
    pieces are never shown to them, so a mention must not reach them either.
    """
    candidates = Membership.objects.filter(
        organization_id=content.organization_id,
        user__email__in=emails,
    ).select_related("user")
    return [
        membership
        for membership in candidates
        if has_capability(membership, Capability.ACCESS_INTERNAL)
        and visible_content(actor_for(membership)).filter(pk=content.pk).exists()
    ]


def _notify_mentions(content, author_id, author_name, emails, event_key):
    recipients = [m.user for m in _members_who_can_see(content, emails) if m.user_id != author_id]
    if not recipients:
        return
    DjangoNotifier().notify_users(
        users=recipients,
        kind="mention",
        organization_id=content.organization_id,
        content_id=content.pk,
        title=content.title,
        actor_user_id=author_id,
        event_key=event_key,
        extra={"author": author_name},
    )


def add_comment(content, author, body, *, kind=CommentKind.NOTE):
    """Save an internal note (the default) and notify each mentioned member who can see the piece."""
    comment = Comment.objects.create(
        organization=content.organization,
        content=content,
        author=author,
        body=body.strip(),
        kind=kind,
    )
    _notify_mentions(
        content,
        author.pk,
        author.get_full_name() or author.email,
        mentioned_emails(body),
        event_key=f"mention:{comment.pk}",
    )
    return comment


def add_chat_message(content, body, *, author=None, typed_name="", approval_link=None):
    """A message in the post chat (D-63, POR-024). Written by a signed-in person, or through an approval link.

    A link message has no account: it keeps the typed name and the link (POR-025). Mentions notify the
    members who can see the piece, as for a note.
    """
    comment = Comment.objects.create(
        organization=content.organization,
        content=content,
        author=author,
        body=body.strip(),
        kind=CommentKind.CHAT,
        typed_name=(typed_name or "").strip(),
        approval_link=approval_link,
    )
    if author is not None:
        author_name = author.get_full_name() or author.email
        author_id = author.pk
    else:
        author_name = comment.typed_name
        author_id = None
    _notify_mentions(content, author_id, author_name, mentioned_emails(body), event_key=f"mention:{comment.pk}")
    _notify_chat(content, author, body, comment)
    return comment


def _chat_recipients(content, author, emails):
    """Who hears about a new post-chat message (NTF-014).

    A client person's message goes to the post's assignees and the client's account managers. A team
    member's message goes to the client people with access to the brand. The author and anyone already
    told by a mention in the same message are left out; only people who can open the post get it (NTF-004).
    """
    author_membership = Membership.objects.filter(organization_id=content.organization_id, user=author).first()
    if author_membership is None:
        return [], None
    if author_membership.role == Role.CLIENT.value:
        candidates = Membership.objects.filter(
            Q(user_id__in=content.assignees.values("pk"))
            | Q(role=Role.ACCOUNT_MANAGER.value, client_accesses__client_id=content.client_id),
            organization_id=content.organization_id,
        )
        url_name = "content_detail"
    else:
        candidates = Membership.objects.filter(
            organization_id=content.organization_id,
            role=Role.CLIENT.value,
            client_accesses__client_id=content.client_id,
        )
        url_name = "portal_detail"
    recipients = [
        membership.user
        for membership in candidates.select_related("user").distinct()
        if membership.user_id != author.pk
        and (membership.user.email or "").lower() not in emails
        and visible_content(actor_for(membership)).filter(pk=content.pk).exists()
    ]
    return recipients, url_name


def _notify_chat(content, author, body, comment):
    """Tell the other side about the message (NTF-014). Chat email is limited by the notifier (NTF-015).

    A message written through an approval link has no account and notifies nobody (it is seen on the link page).
    """
    if author is None:
        return
    recipients, url_name = _chat_recipients(content, author, mentioned_emails(body))
    if not recipients:
        return
    DjangoNotifier().notify_users(
        users=recipients,
        kind="chat_message",
        organization_id=content.organization_id,
        content_id=content.pk,
        url=reverse(url_name, args=[content.pk]),
        # The client may not have this post, or its new title, yet (POR-029).
        title=title_for_client(content) if url_name == "portal_detail" else content.title,
        actor_user_id=author.pk,
        event_key=f"chat:{comment.pk}",
        extra={
            "author": author.get_full_name() or author.email,
            "client": content.client.name,
        },
        thread_key=f"chat:{content.pk}",
    )


def mark_post_messages(messages, user, content, side="portal"):
    """Give each post-chat message its author's own controls on this side (POR-024).

    The portal and the team's Feedbacks tab each have their own routes; both allow only the author.
    """
    edit_name, delete_name = (
        ("content_comment_edit", "content_comment_delete") if side == "team"
        else ("portal_chat_edit", "portal_chat_delete")
    )
    marked = list(messages)
    for message in marked:
        set_controls(
            message,
            mine=bool(user.is_authenticated and message.author_id and message.author_id == user.pk),
            edit_url=reverse(edit_name, args=[content.pk, message.pk]),
            delete_url=reverse(delete_name, args=[content.pk, message.pk]),
        )
    return marked


def chat_messages(content, *, with_deleted=False):
    """The post chat in the order it was written. Internal notes are never in it (D-63)."""
    rows = Comment.all_objects if with_deleted else Comment.objects
    return (
        rows.filter(content=content, kind=CommentKind.CHAT)
        .select_related("author")
        .order_by("created_at", "id")
    )


def can_change_comment(comment, user):
    """Only the author changes a comment (TD-S13, PROPOSAL pending the product owner)."""
    return comment.author_id is not None and comment.author_id == user.pk


def update_comment(comment, body):
    """Replace the text and mark the comment as edited (PRO-004).

    Decided 2026-11-16 (question 3, option B): a person who is mentioned for the first time
    by an edit is notified. People already mentioned before the edit are not notified again.
    A chat message can change only in its first minute (D-168); an internal note has no limit.
    """
    if comment.kind == CommentKind.CHAT:
        require_editable(comment)
    previous = mentioned_emails(comment.body)
    comment.body = body.strip()
    comment.edited_at = timezone.now()
    comment.save(update_fields=["body", "edited_at"])
    new_mentions = mentioned_emails(comment.body) - previous
    if new_mentions:
        author = comment.author
        _notify_mentions(
            comment.content,
            author.pk if author else None,
            (author.get_full_name() or author.email) if author else "",
            new_mentions,
            event_key=f"mention:{comment.pk}:edit:{comment.edited_at.timestamp():.6f}",
        )
    return comment


def delete_comment(comment):
    """Remove the comment from the piece. Notifications already sent stay where they were sent."""
    comment.delete()
