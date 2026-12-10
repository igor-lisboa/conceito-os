from .models import Notification
from .preferences import hidden_inbox_kinds


def unread_notifications(request):
    """Number of unread notifications for the navigation badge. Empty for anonymous users."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"unread_notification_count": 0}
    return {
        "unread_notification_count": visible_notifications(user).filter(read_at__isnull=True).count()
    }


def visible_notifications(user):
    """What the inbox shows: every notification except the kinds the person hid in the inbox (NTF-005)."""
    return Notification.objects.filter(recipient=user).exclude(kind__in=hidden_inbox_kinds(user))
