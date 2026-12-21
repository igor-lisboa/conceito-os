"""The client's general chat (POR-024, DLV-045; D-63, G-11, SEC-017).

One chat per client. The client's people (signed in or through the link) and the team members who can see the
client write in it. A message from a client person notifies the client's account managers; a message from the team
notifies the client people with a login (NTF-014). Chat email is limited per chat per person per hour (NTF-015).
"""

from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Membership
from apps.accounts.roles import Role
from apps.clients.models import Client
from apps.notifications.adapters import DjangoNotifier

from .models import ClientChatMessage


def client_chats_for(actor, organization):
    """The clients whose general chat this visitor may read and write: their own clients only (SEC-017)."""
    return Client.objects.filter(organization_id=organization.pk, pk__in=actor.client_ids, archived_at__isnull=True)


def general_messages(client):
    return ClientChatMessage.objects.filter(client=client).select_related("author").order_by("created_at", "id")


def add_general_message(client, body, *, author=None, typed_name="", approval_link=None):
    """A message in the client's general chat. `author` is None for a message through the approval link."""
    message = ClientChatMessage.objects.create(
        organization_id=client.organization_id,
        client=client,
        author=author,
        body=body.strip(),
        typed_name=(typed_name or "").strip(),
        approval_link=approval_link,
    )
    _notify(client, author, message)
    return message


def _notify(client, author, message):
    if author is None:
        # A link visitor has no account: the account managers hear about it, named by the typed name.
        sender_name, author_id, client_side = message.typed_name, None, True
    else:
        membership = Membership.objects.filter(organization_id=client.organization_id, user=author).first()
        if membership is None:
            return
        sender_name = author.get_full_name() or author.email
        author_id = author.pk
        client_side = membership.role == Role.CLIENT.value

    if client_side:
        # NTF-014: the account managers with access to this client. The team's chat page is their link.
        recipients = Membership.objects.filter(
            organization_id=client.organization_id,
            role=Role.ACCOUNT_MANAGER.value,
            client_accesses__client_id=client.pk,
        )
        url = reverse("client_chat", args=[client.pk])
    else:
        # NTF-014: the client people with a login and access to this client.
        recipients = Membership.objects.filter(
            organization_id=client.organization_id,
            role=Role.CLIENT.value,
            client_accesses__client_id=client.pk,
        )
        url = reverse("portal_list")

    users = [m.user for m in recipients.select_related("user").distinct() if m.user_id != author_id]
    DjangoNotifier().notify_users(
        users=users,
        kind="general_chat_message",
        organization_id=client.organization_id,
        title="",
        actor_user_id=author_id,
        event_key=f"general-chat:{message.pk}",
        url=url,
        extra={"author": sender_name, "client": client.name},
        thread_key=f"general-chat:{client.pk}",
    )


def update_general_message(message, body):
    """The author changes their own message; it is marked as edited (POR-024)."""
    message.body = body.strip()
    message.edited_at = timezone.now()
    message.save(update_fields=["body", "edited_at"])
    return message


def delete_general_message(message):
    """The author removes their own message. Soft delete: the row stays (DAT-010)."""
    message.delete()


def mark_general_messages(messages, user, side):
    """Give each message the author's own controls for this side ("team" or "portal") (POR-024).

    Only the author gets them. A link message has no account, so it never has them.
    """
    marked = list(messages)
    for message in marked:
        message.can_manage = bool(user.is_authenticated and message.author_id and message.author_id == user.pk)
        if not message.can_manage:
            continue
        if side == "team":
            message.edit_url = reverse("client_chat_edit", args=[message.client_id, message.pk])
            message.delete_url = reverse("client_chat_delete", args=[message.client_id, message.pk])
        else:
            message.edit_url = reverse("portal_general_edit", args=[message.client_id, message.pk])
            message.delete_url = reverse("portal_general_delete", args=[message.client_id, message.pk])
    return marked
