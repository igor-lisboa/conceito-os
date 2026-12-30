"""Django adapter for the Notifier port: decides who gets a notification and writes it.

The application layer says WHAT happened (for example "the client was asked to
approve piece 12"). This module decides WHO must know, using the same visibility
rules as the rest of the app, and records one notification per person.
"""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone, translation

from apps.accounts.models import Membership
from apps.accounts.roles import Role
from apps.clients.models import Client
from apps.emails.services import send_email

from .models import KIND_MESSAGES, Notification
from .preferences import email_is_off

CHAT_EMAIL_INTERVAL = timedelta(hours=1)

CLIENT_KINDS = {"client_review", "client_approval_progress"}
# What each role can choose on the settings page (NTF-005): only the kinds that can reach that role.
CLIENT_CHOICES = CLIENT_KINDS | {"strategy_sent", "identity_sent", "chat_message", "general_chat_message"}
CLIENT_ONLY = CLIENT_KINDS | {"strategy_sent", "identity_sent"}
OWNER_ONLY = {"entry_overdue"}
MANAGERS_ONLY = {
    "briefing_sent", "strategy_approved", "strategy_returned", "identity_approved", "identity_returned",
}


def kinds_for(role):
    """The kinds of notification this role can receive, in the order of KIND_MESSAGES."""
    if role == Role.CLIENT.value:
        return [kind for kind in KIND_MESSAGES if kind in CLIENT_CHOICES]
    hidden = set(CLIENT_ONLY)
    if role is not None and role != Role.OWNER.value:
        hidden |= OWNER_ONLY
        if role != Role.ACCOUNT_MANAGER.value:
            hidden |= MANAGERS_ONLY
    return [kind for kind in KIND_MESSAGES if kind not in hidden]


REJECTION_KINDS = {"internal_rejected"}
# Used when a person has not chosen an email language. Confirmed (NTF-010): matches the welcome and
# invitation emails (pt-BR).
DEFAULT_EMAIL_LANGUAGE = "pt-br"


def _with_decider_name(extra):
    """NTF-016: a decision by a team member is named by the person who recorded it (`by_user_id`)."""
    params = dict(extra or {})
    user_id = params.pop("by_user_id", None)
    if user_id is not None:
        user = get_user_model().objects.filter(pk=user_id).first()
        params["by"] = (user.get_full_name() or user.email) if user else ""
    return params


def _can_open(membership, content_id):
    """Whether this person can open the piece at all (NTF-004). Imported here: production imports this module."""
    from apps.core.actors import actor_for
    from apps.production.queries import visible_content

    return visible_content(actor_for(membership)).filter(pk=content_id).exists()


def _recipient_memberships(kind, *, organization_id, client_id, assignee_ids, actor_user_id, content_id=None):
    """Memberships that must hear about this event, without the person who caused it."""
    if kind in CLIENT_KINDS:
        # The end client(s) with access to this brand.
        memberships = Membership.objects.filter(
            organization_id=organization_id,
            role=Role.CLIENT.value,
            client_accesses__client_id=client_id,
        )
    elif kind in REJECTION_KINDS and assignee_ids:
        # Sent back to the people responsible for the post (PRO-049: all assignees are notified).
        memberships = Membership.objects.filter(organization_id=organization_id, user_id__in=assignee_ids)
    else:
        # Owners see everything; account managers see the brands they were given. NTF-013: the piece's
        # assignees hear about it too, if they are team members who can open it (NTF-004).
        base = Membership.objects.filter(organization_id=organization_id).exclude(user_id=actor_user_id)
        managers = list(
            base.filter(
                Q(role=Role.OWNER.value) | Q(role=Role.ACCOUNT_MANAGER.value, client_accesses__client_id=client_id)
            )
            .select_related("user")
            .distinct()
        )
        seen = {m.pk for m in managers}
        assignees = [
            m
            for m in base.filter(user_id__in=assignee_ids or []).exclude(role=Role.CLIENT.value).select_related("user")
            if m.pk not in seen and _can_open(m, content_id)
        ]
        return managers + assignees
    return memberships.exclude(user_id=actor_user_id).select_related("user").distinct()


class DjangoNotifier:
    def notify(
        self,
        *,
        kind,
        organization_id,
        client_id,
        content_id,
        title,
        assignee_ids,
        actor_user_id,
        event_key,
        extra=None,
        exclude_user_ids=(),
    ):
        client_name = Client.objects.filter(pk=client_id).values_list("name", flat=True).first() or ""
        params = {"title": title, "client": client_name, **_with_decider_name(extra)}
        url = reverse("portal_detail", args=[content_id]) if kind in CLIENT_KINDS else reverse(
            "content_detail", args=[content_id]
        )
        if kind not in KIND_MESSAGES:
            raise ValueError(f"Unknown notification kind: {kind}")

        created = []
        for membership in _recipient_memberships(
            kind,
            organization_id=organization_id,
            client_id=client_id,
            assignee_ids=assignee_ids,
            actor_user_id=actor_user_id,
            content_id=content_id,
        ):
            if membership.user_id in exclude_user_ids:
                continue
            notification, was_created = Notification.objects.get_or_create(
                recipient=membership.user,
                event_key=event_key,
                defaults={
                    "organization_id": organization_id,
                    "kind": kind,
                    "params": params,
                    "url": url,
                },
            )
            if was_created:
                created.append(notification)

        for notification in created:
            transaction.on_commit(lambda n=notification: _send_email(n))
        return created

    def notify_assigned(self, *, organization_id, client_id, content_id, title, user_ids, actor_user_id):
        """NTF-012: a person added as an assignee of a post hears about it once per post.

        Only team members who can open the post are told; the event key is per post, so adding the same
        person again later does not send a second message.
        """
        client_name = Client.objects.filter(pk=client_id).values_list("name", flat=True).first() or ""
        memberships = (
            Membership.objects.filter(organization_id=organization_id, user_id__in=user_ids)
            .exclude(role=Role.CLIENT.value)
            .exclude(user_id=actor_user_id)
            .select_related("user")
        )
        users = [m.user for m in memberships if _can_open(m, content_id)]
        return self.notify_users(
            users=users,
            kind="piece_assigned",
            organization_id=organization_id,
            content_id=content_id,
            title=title,
            actor_user_id=actor_user_id,
            event_key=f"piece_assigned:{content_id}",
            extra={"client": client_name},
        )

    def notify_users(
        self,
        *,
        users,
        kind,
        organization_id,
        title,
        actor_user_id,
        event_key,
        content_id=None,
        url=None,
        extra=None,
        thread_key="",
    ):
        """Notify a given list of people (mentions, task assignments: the recipients are named by the caller).

        A `thread_key` marks a chat message: its email is limited to once per chat per person per hour (NTF-015).
        """
        if kind not in KIND_MESSAGES:
            raise ValueError(f"Unknown notification kind: {kind}")
        params = {"title": title, **(extra or {})}
        if url is None:
            url = reverse("content_detail", args=[content_id])

        created = []
        for user in users:
            if user.pk == actor_user_id:
                continue
            notification, was_created = Notification.objects.get_or_create(
                recipient=user,
                event_key=event_key,
                defaults={
                    "organization_id": organization_id,
                    "kind": kind,
                    "params": params,
                    "url": url,
                    "thread_key": thread_key,
                },
            )
            if was_created:
                created.append(notification)
        for notification in created:
            transaction.on_commit(lambda n=notification: _send_email(n))
        return created


def _send_email(notification):
    """Email copy of a notification, in the recipient's chosen language (NTF-010).

    A failed send is recorded with the email (NTF-017); the in-app notification stays.
    """
    recipient = notification.recipient
    if not recipient.email:
        return
    if email_is_off(recipient, notification.kind):
        return  # the person turned this kind of email off (NTF-005)
    if notification.thread_key and _chat_email_sent_recently(notification):
        return  # NTF-015: one chat email per chat per person per hour
    language = recipient.language or DEFAULT_EMAIL_LANGUAGE
    with translation.override(language):
        message = notification.message
        body = f"{message}\n\n{settings.SITE_URL}{notification.url}\n\n-- MídiaOS"
        subject = f"MídiaOS: {message}"
    sent = send_email(
        kind=notification.kind, to=recipient.email, recipient=recipient, organization=notification.organization,
        subject=subject, text=body, language=language,
    )
    if sent and notification.thread_key:
        notification.emailed_at = timezone.now()
        notification.save(update_fields=["emailed_at"])


def _chat_email_sent_recently(notification):
    since = timezone.now() - CHAT_EMAIL_INTERVAL
    return (
        Notification.objects.filter(
            recipient_id=notification.recipient_id,
            thread_key=notification.thread_key,
            emailed_at__gte=since,
        )
        .exclude(pk=notification.pk)
        .exists()
    )
