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
    "chat_message": "{author} wrote on “{title}” for {client}.",
    "piece_assigned": "You were added to “{title}” for {client}.",
    "general_chat_message": "{author} wrote in the general chat for {client}.",
    "entry_overdue": "“{title}” of {client} was due on {due} and is not marked as paid.",
    "briefing_sent": "{title} sent the briefing.",
    "strategy_sent": "The strategy of {title} is waiting for your approval.",
    "strategy_approved": "{title} approved the strategy.",
    "strategy_returned": "{title} asked for changes in the strategy.",
    "identity_sent": "The visual identity of {title} is waiting for your approval.",
    "identity_approved": "{title} approved the visual identity.",
    "identity_returned": "{title} asked for changes in the visual identity.",
    "plan_assigned": "The 30-day plan of {title} gave you posts to write: {count}.",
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
    "chat_message": gettext_lazy("New message in a post chat"),
    "piece_assigned": gettext_lazy("I was added to a piece"),
    "general_chat_message": gettext_lazy("New message in a client's general chat"),
    "entry_overdue": gettext_lazy("A client's payment is late"),
    "briefing_sent": gettext_lazy("A client sent the briefing"),
    "strategy_sent": gettext_lazy("Strategy waiting for my approval"),
    "strategy_approved": gettext_lazy("Client approved the strategy"),
    "strategy_returned": gettext_lazy("Client asked for changes in the strategy"),
    "identity_sent": gettext_lazy("Visual identity waiting for my approval"),
    "identity_approved": gettext_lazy("Client approved the visual identity"),
    "identity_returned": gettext_lazy("Client asked for changes in the visual identity"),
    "plan_assigned": gettext_lazy("A 30-day plan gave me posts"),
}


# How a client decision was given, shown after the message (NTF-016). A portal decision adds nothing.
HOW_MESSAGES = {
    "manual": "Recorded by {by}, manual.",
    "link": "{by}, via approval link.",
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
    # The chat this message belongs to (NTF-015). Chat email is limited per chat per person per hour.
    thread_key = models.CharField(max_length=120, blank=True, default="")
    emailed_at = models.DateTimeField(null=True, blank=True)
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
        text = gettext(KIND_MESSAGES[self.kind]).format(**self.params)
        how = self.params.get("how")
        if how in HOW_MESSAGES:
            text = f"{text} {gettext(HOW_MESSAGES[how]).format(by=self.params.get('by', ''))}"
        return text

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
