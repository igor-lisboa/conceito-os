"""What was asked of the AI: who, when, how much it used and what it cost (AI-003, ARC-007)."""

from django.conf import settings
from django.db import models

from apps.core.models import UUIDModel


class AiCall(UUIDModel):
    """One request to a provider. Never the text itself: that stays with the record it was asked for."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    task = models.CharField(max_length=40)
    provider = models.CharField(max_length=40)
    units_in = models.PositiveIntegerField(default=0)
    units_out = models.PositiveIntegerField(default=0)
    # In US dollars, as the provider said. Empty = the provider did not say: shown as N/D, never as zero.
    cost = models.DecimalField(max_digits=10, decimal_places=6, null=True, blank=True)
    worked = models.BooleanField(default=False)
    asked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    asked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-asked_at", "-id"]
