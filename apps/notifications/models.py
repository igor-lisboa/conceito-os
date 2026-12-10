from django.conf import settings
from django.db import models
from django.utils.translation import gettext, gettext_lazy

from apps.core.models import UUIDModel

# What each notification says. The text is an English msgid with named placeholders;
# it is translated when shown, so the same notification reads in the viewer's language.
KIND_MESSAGES = {
    "client_review": "“{title}” for {client} is waiting for your approval.",
    "client_approval_progress": (
        "{approved} of {needed} approvals so far for “{title}” from {client}. Please approve it if you agree."
    ),
    "internal_review": "“{title}” for {client} is ready for internal review.",
    "changes_requested": "{client} asked for changes on “{title}”.",
    "approved_by_client": "{client} approved “{title}”.",
    "internal_rejected": "“{title}” needs changes before it goes to the client.",
    "publish_failed": "Publishing “{title}” failed: {reason}",
    "mention": "{author} mentioned you on “{title}”.",
    "task_assigned": "You were assigned the task “{title}”.",
    "task_due_soon": "The task “{title}” is due on {due}.",
}

# The name of each kind on the email settings page (NTF-005).
KIND_LABELS = {
    "internal_review": gettext_lazy("Piece ready for internal review"),
    "internal_rejected": gettext_lazy("Piece sent back to production"),
    "client_review": gettext_lazy("Piece waiting for client approval"),
    "client_approval_progress": gettext_lazy("Client approval progress"),
    "changes_requested": gettext_lazy("Client asked for changes"),
    "approved_by_client": gettext_lazy("Client approved a piece"),
    "publish_failed": gettext_lazy("Publishing failed"),
    "mention": gettext_lazy("Someone mentioned me"),
    "task_assigned": gettext_lazy("A task was assigned to me"),
    "task_due_soon": gettext_lazy("A task of mine is due soon"),
}


class Notification(UUIDModel):
    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    kind = models.CharField(max_length=40, choices=[(kind, kind) for kind in KIND_MESSAGES])
    params = models.JSONField(default=dict, blank=True)
    url = models.CharField(max_length=300)
    # Same event + same person = one notification, even if the event is processed twice.
    event_key = models.CharField(max_length=200)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["recipient", "event_key"], name="unique_notification_per_event"),
        ]

    def __str__(self):
        return self.message

    @property
    def message(self):
        return gettext(KIND_MESSAGES[self.kind]).format(**self.params)

    @property
    def is_unread(self):
        return self.read_at is None


class NotificationPreference(UUIDModel):
    """Whether a person gets one kind of notification in the inbox and/or by email (NTF-005, PROPOSAL).

    Without a row both are on. A notification the inbox hides is still saved, so an event is never
    written twice (NTF-003).
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    kind = models.CharField(max_length=40, choices=[(kind, kind) for kind in KIND_MESSAGES])
    inbox_enabled = models.BooleanField(default=True)
    email_enabled = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "kind"], name="unique_notification_preference_per_kind"),
        ]
