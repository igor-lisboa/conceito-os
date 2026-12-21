"""Client approval links (DLV-040, POR-019 to POR-022, DAT-016, DAT-017, SEC-018, EVT-007).

A link lets a client approve without signing in (D-61). Only the hash of the token is stored for lookup;
the token itself is kept encrypted, so the team can copy it again (G-29). The expiry is not stored: it is
the creation date plus the client's current number of days (POR-020), so a change applies to the active link.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.accounts.fields import EncryptedSecretField
from apps.core.models import SoftDeleteModel, UUIDModel


class ApprovalLink(UUIDModel):
    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    client = models.ForeignKey("clients.Client", on_delete=models.CASCADE, related_name="approval_links")
    # Lookup by hash only (SEC-018). The plain token never goes to the database or the logs.
    token_hash = models.CharField(max_length=64, unique=True)
    # Encrypted at rest with MFA_ENCRYPTION_KEY (G-29). Read in Python as the plain token, for Copy.
    token = EncryptedSecretField(max_length=400)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        db_table = "approval_links"  # the table of the data model (DAT-016)
        ordering = ["-created_at"]
        constraints = [
            # DAT-016, EVT-007: at most one link per client that is not revoked.
            models.UniqueConstraint(
                fields=["client"], condition=Q(revoked_at__isnull=True), name="one_active_approval_link_per_client",
            ),
        ]

    def __str__(self):
        return f"approval link of {self.client_id}"


class ApprovalLinkAccess(UUIDModel):
    """One opening of a link page (POR-017, POR-022, SEC-021). Personal data (G-28).

    Append-only: a row is written once and never changed by the application (SEC-016 style).
    """

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    approval_link = models.ForeignKey(ApprovalLink, on_delete=models.PROTECT, related_name="accesses")
    at = models.DateTimeField(auto_now_add=True)
    ip_address = models.CharField(max_length=45, blank=True, default="")
    user_agent = models.CharField(max_length=300, blank=True, default="")
    # The name typed on the link page (POR-016); filled in by DLV-042 and DLV-043.
    typed_name = models.CharField(max_length=160, blank=True, default="")

    class Meta:
        db_table = "approval_link_accesses"
        ordering = ["-at"]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("Link access rows are append-only.")
        super().save(*args, **kwargs)


class ClientChatMessage(SoftDeleteModel):
    """The client's general chat (POR-024, DLV-045, G-11). Text only; never internal notes.

    Stored in the `chat_messages` table of the data model. A post chat stays in `comments` (G-82).
    A message through the approval link has no account: the typed name and the link are kept.
    """

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    client = models.ForeignKey("clients.Client", on_delete=models.CASCADE, related_name="general_chat")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    body = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)
    edited_at = models.DateTimeField(null=True, blank=True)
    typed_name = models.CharField(max_length=160, blank=True, default="")
    approval_link = models.ForeignKey(
        ApprovalLink, null=True, blank=True, on_delete=models.PROTECT, related_name="+",
    )

    class Meta:
        db_table = "chat_messages"
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"General chat of {self.client_id}"
