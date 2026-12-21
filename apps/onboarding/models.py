"""Onboarding and offboarding checklists (DLV-062; ONB-011 to ONB-017; D-75, D-81, D-82).

A checklist belongs to one client. Its steps are the fixed defaults of D-81 plus steps the team adds for
that client only. A default step is never deleted, only hidden on that client (D-82); a custom step can be
deleted. Progress is computed from the steps, never stored (DAT-019).
"""

from django.conf import settings
from django.db import models

from apps.core.choices import translated_choices
from apps.core.enums import LabeledEnum
from apps.core.models import SoftDeleteModel, UUIDModel


class ChecklistKind(LabeledEnum):
    ONBOARDING = ("onboarding", "Onboarding")
    OFFBOARDING = ("offboarding", "Offboarding")


class ChecklistArea(LabeledEnum):
    """The four areas, in the order of ONB-012."""

    ADMINISTRATIVE = ("administrative", "Administrative")
    FINANCIAL = ("financial", "Financial")
    CLIENT_SERVICE = ("client_service", "Client service")
    OPERATIONAL = ("operational", "Operational")


class Checklist(UUIDModel):
    """One checklist of one kind for one client. A client has at most one of each kind (ONB-017)."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    client = models.ForeignKey("clients.Client", on_delete=models.CASCADE, related_name="checklists")
    kind = models.CharField(max_length=20, choices=translated_choices(ChecklistKind))
    started_at = models.DateTimeField(auto_now_add=True)
    started_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        db_table = "checklists"
        constraints = [
            models.UniqueConstraint(fields=["client", "kind"], name="unique_checklist_per_client_kind"),
        ]

    def __str__(self):
        return f"{self.kind} · {self.client}"


class ChecklistStep(SoftDeleteModel):
    """One step of a checklist. `title` is the English identifier for a default step (translated on display)."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    checklist = models.ForeignKey(Checklist, on_delete=models.CASCADE, related_name="steps")
    area = models.CharField(max_length=20, choices=translated_choices(ChecklistArea))
    title = models.CharField(max_length=200)
    is_default = models.BooleanField(default=False)
    position = models.PositiveIntegerField(default=0)
    done_at = models.DateTimeField(null=True, blank=True)
    done_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    note = models.TextField(blank=True)
    hidden_at = models.DateTimeField(null=True, blank=True)
    hidden_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        db_table = "checklist_steps"
        ordering = ["position", "title"]

    def __str__(self):
        return self.title
