"""Leads and proposals, typed in by the team. No research, no automation (PD-02)."""

from django.conf import settings
from django.db import models

from apps.core.choices import translated_choices
from apps.core.currency import Currency, format_money
from apps.core.enums import LabeledEnum
from apps.core.models import SoftDeleteModel, UUIDModel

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
    # Why the lead declined, the last time it did (CRM-010). Shown while it is in that column.
    decline_reason = models.CharField(max_length=300, blank=True, default="")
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


class OutreachDraft(UUIDModel):
    """A first message written by the AI for one lead (CRM-004, CRM-020). The product never sends it."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="drafts")
    text = models.TextField()
    # What the text was written from (CRM-009): the rationale and the day it was looked up.
    evidence = models.TextField()
    evidence_date = models.DateField()
    provider = models.CharField(max_length=40)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    edited_at = models.DateTimeField(null=True, blank=True)  # empty = still exactly what the AI wrote (AI-007)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [models.UniqueConstraint(
            fields=["lead"], condition=models.Q(approved_at__isnull=True), name="uniq_open_outreach_draft")]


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


class DocumentKind(LabeledEnum):
    PROPOSAL = ("proposal", "Proposal")
    CONTRACT = ("contract", "Contract")


class DocumentTemplate(SoftDeleteModel):
    """The agency's own text to start a proposal or a contract from (ONB-001, ONB-003)."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    kind = models.CharField(max_length=20, choices=translated_choices(DocumentKind))
    name = models.CharField(max_length=120)
    # {section key: text}; the sections of each kind are in documents.py. The text may hold {placeholders}.
    sections = models.JSONField(default=dict)
    # A contract template is used only after a legal professional reviewed this very text (ONB-003).
    reviewed_by = models.CharField(max_length=160, blank=True, default="")
    reviewed_on = models.DateField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "document_templates"
        ordering = ["name", "id"]

    def __str__(self):
        return self.name

    @property
    def is_ready(self):
        return self.kind != DocumentKind.CONTRACT.value or self.reviewed_on is not None


class ProposalDocument(UUIDModel):
    """One version of the text of a proposal, or of its contract (ONB-002, ONB-021). Once sent it never changes."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    proposal = models.ForeignKey(Proposal, on_delete=models.CASCADE, related_name="documents")
    kind = models.CharField(max_length=20, choices=translated_choices(DocumentKind))
    number = models.PositiveIntegerField()
    sections = models.JSONField(default=dict)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # The team says it sent the document: the platform sends nothing by itself.
    sent_on = models.DateField(null=True, blank=True)
    sent_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    in_portal = models.BooleanField(default=False)
    # The answer, as the team recorded it. `accepted` is None until there is one; for a contract it means signed.
    accepted = models.BooleanField(null=True, blank=True)
    answered_on = models.DateField(null=True, blank=True)
    answered_by = models.CharField(max_length=160, blank=True, default="")
    signed_url = models.URLField(max_length=500, blank=True, default="")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        db_table = "proposal_documents"
        ordering = ["kind", "-number"]
        constraints = [
            models.UniqueConstraint(fields=["proposal", "kind", "number"], name="unique_document_version"),
        ]

    def __str__(self):
        return f"{self.proposal} · {self.kind} {self.number}"

    @property
    def is_draft(self):
        return self.sent_on is None
