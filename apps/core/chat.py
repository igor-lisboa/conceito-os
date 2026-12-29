"""What every chat shares: the post chat, a client's general chat and a campaign's team chat (POR-024, D-168).

- A message can be edited for one minute after it is sent. After that the text is final, on every side.
- Deleting is a soft delete with no time limit. The message leaves the thread for everyone. The owner can ask a
  team page to show the deleted ones; the portal and the approval link never do.
"""

import datetime as dt

from django.utils import timezone

from apps.accounts.permissions import Capability, has_capability

from .exceptions import DomainError

EDIT_WINDOW = dt.timedelta(minutes=1)


def can_edit_now(message, now=None):
    return message.deleted_at is None and (now or timezone.now()) - message.created_at <= EDIT_WINDOW


def require_editable(message):
    """Raise when the minute is over. The server is the rule; the page only hides the button (D-168)."""
    if not can_edit_now(message):
        raise DomainError("A message can only be edited for 1 minute after it is sent.")


def set_controls(message, *, mine, edit_url=None, delete_url=None):
    """What the thread shows on one message: whose side it is on, and the author's own Edit and Delete."""
    message.is_mine = mine
    message.can_manage = mine and message.deleted_at is None
    message.can_edit = message.can_manage and can_edit_now(message)
    if message.can_manage:
        message.edit_url = edit_url
        message.delete_url = delete_url
    return message


def deleted_view(request, everything):
    """The owner's switch for deleted messages on a team page. `everything` includes the deleted rows.

    Returns the template context; `showing_deleted` is what the page passes on when it reads the thread.
    """
    allowed = has_capability(request.membership, Capability.SEE_DELETED_MESSAGES)
    showing = allowed and request.GET.get("deleted") == "1"
    return {
        "showing_deleted": showing,
        "has_deleted": allowed and everything.filter(deleted_at__isnull=False).exists(),
    }
