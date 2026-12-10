"""What a person wants to see in the inbox and to get by email, per kind (NTF-005, PROPOSAL)."""

from .models import NotificationPreference


def hidden_inbox_kinds(user):
    """Kinds the person turned off in the inbox. Their notifications are saved but not shown."""
    return set(NotificationPreference.objects.filter(user=user, inbox_enabled=False).values_list("kind", flat=True))


def email_is_off(user, kind):
    return NotificationPreference.objects.filter(user=user, kind=kind, email_enabled=False).exists()
