"""Leads and proposals, typed in by the team. No research, no automation (PD-02)."""

from django.conf import settings
from django.db import models

from apps.core.choices import translated_choices
from apps.core.currency import Currency, format_money
from apps.core.enums import LabeledEnum
from apps.core.models import UUIDModel

# Stored in place of a lead's name once its personal data is anonymized. Shown translated in the UI.
ANONYMIZED_NAME = "Anonymized lead"


class LeadStage(LabeledEnum):
    """The six columns of the CRM board, in order (CRM-001, D-74)."""

    TO_CONTACT = ("to_contact", "To contact")
    COLD = ("cold", "Cold")
    WARM = ("warm", "Warm")
    HOT = ("hot", "Hot")
    CLOSED = ("closed", "Contract signed")
    DECLINED = ("declined", "Declined")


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


class LeadFit(LabeledEnum):
    """How well a lead fits the agency (CRM-003). PROPOSAL values, decided 2026-12-22 (D-123)."""

    LOW = ("low", "Low")
    MEDIUM = ("medium", "Medium")
    HIGH = ("high", "High")


class Lead(UUIDModel):
    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    name = models.CharField(max_length=120)
    source = models.CharField(max_length=20, choices=translated_choices(LeadSource), default=LeadSource.OTHER.value)
    stage = models.CharField(max_length=20, choices=translated_choices(LeadStage), default=LeadStage.TO_CONTACT.value)
    # Opt-out or objection (CRM-007, states-events): set when recorded, cleared when undone. Blocks new outreach.
    opted_out_at = models.DateTimeField(null=True, blank=True, editable=False)
    contact = models.CharField(max_length=160, blank=True)
    next_action = models.CharField(max_length=160, blank=True)
    next_action_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    # CRM-003 (D-123): the lookup date, fit, owner and rationale. Empty on leads made before them: shown as N/D.
    lookup_date = models.DateField(null=True, blank=True)
    fit = models.CharField(max_length=10, choices=translated_choices(LeadFit), blank=True, default="")
    owner = models.ForeignKey(
        "accounts.Membership", null=True, blank=True, on_delete=models.SET_NULL, related_name="owned_leads",
    )
    rationale = models.TextField(blank=True)
    # Set when the personal data was anonymized (DAT-011, D-17). Anonymized leads are read-only.
    anonymized_at = models.DateTimeField(null=True, blank=True, editable=False)
    # The client made from this lead when it was converted (CRM-008). Empty until then.
    client = models.ForeignKey(
        "clients.Client", null=True, blank=True, on_delete=models.SET_NULL, related_name="leads"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]

    def __str__(self):
        return self.name

    @property
    def is_anonymized(self):
        return self.anonymized_at is not None

    @property
    def opted_out(self):
        return self.opted_out_at is not None


class LeadMove(UUIDModel):
    """One move of a lead between columns: who, when, from and to (CRM-016). Never edited."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="moves")
    from_stage = models.CharField(max_length=20, choices=translated_choices(LeadStage))
    to_stage = models.CharField(max_length=20, choices=translated_choices(LeadStage))
    moved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    moved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-moved_at", "-id"]


class Proposal(UUIDModel):
    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    lead = models.ForeignKey(Lead, null=True, blank=True, on_delete=models.SET_NULL, related_name="proposals")
    client = models.ForeignKey(
        "clients.Client", null=True, blank=True, on_delete=models.SET_NULL, related_name="proposals"
    )
    title = models.CharField(max_length=160)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    # Each amount keeps its own currency; nothing is converted (D-130, ONB-018).
    currency = models.CharField(max_length=3, choices=translated_choices(Currency), default=Currency.BRL.value)
    status = models.CharField(
        max_length=20, choices=translated_choices(ProposalStatus), default=ProposalStatus.DRAFT.value
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]

    def __str__(self):
        return self.title

    @property
    def amount_display(self):
        return format_money(self.amount, self.currency)
