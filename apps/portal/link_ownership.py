"""A link visitor can change the messages they wrote through the link (DLV-044, D-118).

A link visitor has no account, so the browser session remembers the messages it posted through a link. Only those
messages can be edited or deleted from that browser. Clearing cookies, or using another browser, loses the right.
This is a weaker proof of authorship than an account, and the decision accepts that (D-118).
"""

from django.urls import reverse

from apps.core.chat import set_controls

SESSION_KEY = "link_chat_messages"
LIMIT = 200  # the most recent messages a session remembers


def _key(kind, pk):
    return f"{kind}:{pk}"


def remember(request, kind, pk):
    """Record that this browser wrote the message `pk` ("post" or "general") through a link."""
    kept = [key for key in request.session.get(SESSION_KEY, []) if key != _key(kind, pk)]
    kept.append(_key(kind, pk))
    request.session[SESSION_KEY] = kept[-LIMIT:]


def owns(request, kind, pk):
    return _key(kind, pk) in request.session.get(SESSION_KEY, [])


def mark(request, messages, kind, token, edit_name, delete_name):
    """Give each link message its own edit and delete controls, only for the browser that wrote it."""
    marked = list(messages)
    for message in marked:
        set_controls(
            message,
            mine=bool(message.author_id is None and message.approval_link_id and owns(request, kind, message.pk)),
            edit_url=reverse(edit_name, args=[token, message.pk]),
            delete_url=reverse(delete_name, args=[token, message.pk]),
        )
    return marked
