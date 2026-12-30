"""Every email the platform sends, each try to send it, and each time it was opened (NTF-017 to NTF-022).

Read by the platform administrator only. A personal link (activation, new password) is never stored: see `secret`.
"""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.models import UUIDModel


class EmailStatus(models.TextChoices):
    PENDING = "pending", _("Not confirmed")  # written before the send: it stays when the server stops halfway
    SENT = "sent", _("Sent out")
    FAILED = "failed", _("Failed")


class Email(UUIDModel):
    organization = models.ForeignKey("accounts.Organization", null=True, on_delete=models.CASCADE, related_name="+")
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    kind = models.CharField(max_length=40)
    to = models.EmailField()
    subject = models.CharField(max_length=500)
    language = models.CharField(max_length=10)
    text = models.TextField()
    html = models.TextField()
    # Which personal link the text has. The text keeps SECRET_MARK in its place, and each send makes a new link.
    secret = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=10, choices=EmailStatus.choices, default=EmailStatus.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["-created_at"], name="email_newest")]


class EmailAttempt(UUIDModel):
    """One try to send. The history of an email: rows are only added."""

    organization = models.ForeignKey("accounts.Organization", null=True, on_delete=models.CASCADE, related_name="+")
    email = models.ForeignKey(Email, on_delete=models.CASCADE, related_name="attempts")
    at = models.DateTimeField(auto_now_add=True)
    worked = models.BooleanField()
    error = models.TextField(blank=True)
    # Empty = the platform sent it by itself. A name = the administrator who asked to send it again.
    asked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-at", "-id"]


class EmailOpen(UUIDModel):
    """One request for the invisible image of an email, with everything the request said about who made it."""

    organization = models.ForeignKey("accounts.Organization", null=True, on_delete=models.CASCADE, related_name="+")
    email = models.ForeignKey(Email, on_delete=models.CASCADE, related_name="opens")
    at = models.DateTimeField(auto_now_add=True)
    address = models.CharField(max_length=64, blank=True)
    device = models.CharField(max_length=500, blank=True)
    headers = models.JSONField(default=dict)

    class Meta:
        ordering = ["-at", "-id"]

    @property
    def by_mail_service(self):
        """The mail service asked for the image, so the address and the device are the service's, not the person's."""
        return any(name in self.device for name in ("GoogleImageProxy", "YahooMailProxy"))
