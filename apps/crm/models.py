"""Leads and proposals, typed in by the team. No research, no automation (PD-02)."""

from django.db import models

from apps.core.choices import translated_choices
from apps.core.enums import LabeledEnum
from apps.core.models import UUIDModel

# Stored in place of a lead's name once its personal data is anonymized. Shown translated in the UI.
ANONYMIZED_NAME = "Anonymized lead"


class LeadStage(LabeledEnum):
    NEW = ("new", "New")
    CONTACTED = ("contacted", "Contacted")
    MEETING = ("meeting", "Meeting")
    WON = ("won", "Won")
    LOST = ("lost", "Lost")


class LeadSource(LabeledEnum):
    REFERRAL = ("referral", "Referral")
    INSTAGRAM = ("instagram", "Instagram")
    WEBSITE = ("website", "Website")
    OTHER = ("other", "Other")


class ProposalStatus(LabeledEnum):
    DRAFT = ("draft", "Draft")
    SENT = ("sent", "Sent")
    ACCEPTED = ("accepted", "Accepted")
    REJECTED = ("rejected", "Rejected")


class Lead(UUIDModel):
    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    name = models.CharField(max_length=120)
    source = models.CharField(max_length=20, choices=translated_choices(LeadSource), default=LeadSource.OTHER.value)
    stage = models.CharField(max_length=20, choices=translated_choices(LeadStage), default=LeadStage.NEW.value)
    contact = models.CharField(max_length=160, blank=True)
    next_action = models.CharField(max_length=160, blank=True)
    next_action_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    # Set when the personal data was anonymized (DAT-011, D-17). Anonymized leads are read-only.
    anonymized_at = models.DateTimeField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]

    def __str__(self):
        return self.name

    @property
    def is_anonymized(self):
        return self.anonymized_at is not None


class Proposal(UUIDModel):
    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    lead = models.ForeignKey(Lead, null=True, blank=True, on_delete=models.SET_NULL, related_name="proposals")
    client = models.ForeignKey(
        "clients.Client", null=True, blank=True, on_delete=models.SET_NULL, related_name="proposals"
    )
    title = models.CharField(max_length=160)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(
        max_length=20, choices=translated_choices(ProposalStatus), default=ProposalStatus.DRAFT.value
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]

    def __str__(self):
        return self.title
