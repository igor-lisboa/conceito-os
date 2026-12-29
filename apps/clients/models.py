from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.choices import translated_choices
from apps.core.currency import Currency
from apps.core.enums import LabeledEnum
from apps.core.models import SoftDeleteModel, UUIDModel
from apps.production.domain.content import (
    CLIENT_APPROVAL_ALL,
    CLIENT_APPROVAL_ANY,
    CLIENT_APPROVAL_MINIMUM,
)

# How many people of the client must approve (PRO-007, CLI-010). See ClientApprovalPolicy in the domain.
APPROVAL_MODE_CHOICES = [
    (CLIENT_APPROVAL_ANY, _("Any one person")),
    (CLIENT_APPROVAL_ALL, _("Every person with access")),
    (CLIENT_APPROVAL_MINIMUM, _("At least a set number")),
]
# 0 in minimum mode means client approval is not required; the most is the number of approvers (CLI-010).


class Client(UUIDModel):
    """A brand served by the agency (not the platform subscriber)."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="clients")
    name = models.CharField(max_length=120)
    # The brand's own contact email (CLI-012). The people who approve are separate: they are
    # end-client members with access to this brand.
    email = models.EmailField(blank=True)
    # General tab of the client record (DLV-020, CLI-014): who to talk to, what the brand is, its logo.
    contact_name = models.CharField(max_length=120, blank=True, default="")
    phone = models.CharField(max_length=30, blank=True, default="")
    niche = models.CharField(max_length=120, blank=True, default="")
    # Company data (CLI-015). CNPJ and postal code are free text until their input masks are built (DLV-010).
    company_name = models.CharField(max_length=120, blank=True, default="")
    legal_name = models.CharField(max_length=150, blank=True, default="")
    cnpj = models.CharField(max_length=18, blank=True, default="")
    # The company's country (Igor, 2026-12-28): Brazil's document is the CNPJ mask; others are free text.
    country = models.CharField(max_length=2, default="BR")
    address = models.CharField(max_length=255, blank=True, default="")
    postal_code = models.CharField(max_length=20, blank=True, default="")
    logo_url = models.URLField(max_length=500, blank=True, default="")
    # Administrative tab, owner only (DLV-021, CLI-017). Nothing here is billed yet: the fee feeds
    # Finance later (CLI-019, DLV-073).
    plan = models.CharField(max_length=60, blank=True, default="")
    monthly_fee = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    fee_currency = models.CharField(max_length=3, choices=translated_choices(Currency), default=Currency.BRL.value)
    starts_on = models.DateField(null=True, blank=True)
    contract_months = models.PositiveSmallIntegerField(null=True, blank=True)
    due_day = models.PositiveSmallIntegerField(null=True, blank=True)
    contract = models.TextField(blank=True, default="")
    admin_notes = models.TextField(blank=True, default="")
    # When True, content must be approved by the client before it can be scheduled.
    client_approval_required = models.BooleanField(default=True)
    approval_mode = models.CharField(max_length=10, choices=APPROVAL_MODE_CHOICES, default=CLIENT_APPROVAL_ANY)
    approval_minimum = models.PositiveSmallIntegerField(default=1)
    # Approval section (DLV-022, CLI-018, D-61, D-62). Without login, one approval decides and the rule is fixed.
    approval_without_login = models.BooleanField(default=False)
    # The approval link expires after link_valid_days when link_expires is on (1 to 365, default 30).
    link_expires = models.BooleanField(default=True)
    link_valid_days = models.PositiveSmallIntegerField(default=30)
    # Archived clients disappear from lists and accept no new content. Nothing is deleted.
    archived_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["organization", "name"], name="unique_client_name_per_org"),
        ]

    @property
    def accounts_by_network(self):
        """[(network label, [handles])] of the accounts in use, in the order of the networks (CLI-027)."""
        found = {}
        for account in self.network_handles.all():
            if account.enabled and account.handle:
                found.setdefault(account.network, []).append(account.handle)
        return [(label, found[code]) for code, label in NETWORK_CHOICES if code in found]

    def __str__(self):
        return self.name


# The social networks a client can be on (CLI-016). No passwords are ever stored (SEC-014).
NETWORK_CHOICES = [
    ("instagram", "Instagram"),
    ("facebook", "Facebook"),
    ("tiktok", "TikTok"),
    ("youtube", "YouTube"),
    ("linkedin", "LinkedIn"),
    ("whatsapp", "WhatsApp"),
    ("telegram", "Telegram"),
    ("twitter", "Twitter (X)"),
]


class ClientNetworkHandle(UUIDModel):
    """One account of a client on a network, by its @handle (CLI-016, CLI-027, D-186). A client may have several.

    An account taken off the client keeps its row with `enabled` False: the posts made for it still say its name."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="network_handles")
    network = models.CharField(max_length=20, choices=NETWORK_CHOICES)
    handle = models.CharField(max_length=60, blank=True, default="")
    enabled = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["client", "network", "handle"], name="unique_client_network_account"),
        ]
        ordering = ["network", "handle"]

    def __str__(self):
        return f"{self.client} {self.network}"


class ClientAccess(SoftDeleteModel):
    """Lets one membership see one client. Owners see every client without these rows."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="accesses")
    membership = models.ForeignKey("accounts.Membership", on_delete=models.CASCADE, related_name="client_accesses")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["client", "membership"], name="unique_client_access"),
        ]

    def __str__(self):
        return f"{self.membership} -> {self.client}"


class ClientBriefing(UUIDModel):
    """The brand briefing: answers the strategy team needs before creating content."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    client = models.OneToOneField(Client, on_delete=models.CASCADE, related_name="briefing")
    objective = models.TextField(blank=True)
    audience = models.TextField(blank=True)
    tone_of_voice = models.TextField(blank=True)
    competitors = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Briefing of {self.client}"


XRAY_TODO, XRAY_IN_PROGRESS, XRAY_DONE = "todo", "in_progress", "done"
XRAY_STATUS_CHOICES = [
    (XRAY_TODO, _("To do")),
    (XRAY_IN_PROGRESS, _("In progress")),
    (XRAY_DONE, _("Done")),
]


class BrandXray(UUIDModel):
    """The brand X-ray of one client (CLI-020, D-78). It replaces the briefing; the briefing rows are kept."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    client = models.OneToOneField(Client, on_delete=models.CASCADE, related_name="brand_xray")
    diagnosis = models.TextField(blank=True, default="")
    persona = models.TextField(blank=True, default="")
    competition = models.TextField(blank=True, default="")
    objective = models.TextField(blank=True, default="")
    tone_of_voice = models.TextField(blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Brand X-ray of {self.client}"


class XrayActionItem(UUIDModel):
    """One item of the X-ray action plan (CLI-021): To do, In progress or Done."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    xray = models.ForeignKey(BrandXray, on_delete=models.CASCADE, related_name="action_items")
    text = models.CharField(max_length=200)
    status = models.CharField(max_length=20, choices=XRAY_STATUS_CHOICES, default=XRAY_TODO)
    position = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["position", "created_at"]

    def __str__(self):
        return self.text


class AssetKind(LabeledEnum):
    LOGO = ("logo", "Logo")
    FONT = ("font", "Font")
    TEMPLATE = ("template", "Template")
    REFERENCE = ("reference", "Reference")
    OTHER = ("other", "Other")


class BrandAsset(UUIDModel):
    """A link to a brand file kept elsewhere (Drive, Dropbox...). Files are not uploaded yet (PD-03)."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="assets")
    title = models.CharField(max_length=120)
    kind = models.CharField(max_length=20, choices=translated_choices(AssetKind), default=AssetKind.OTHER.value)
    url = models.URLField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["kind", "title"]

    def __str__(self):
        return self.title


class Campaign(SoftDeleteModel):
    """A group of pieces for one client over a period (CAL-001). Soft deleted, never removed (DAT-007)."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name="campaigns")
    name = models.CharField(max_length=120)
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    # D-169 (Igor, 2026-12-29): what the campaign is for and its agenda. Audience and reference are a PROPOSAL.
    objective = models.CharField(max_length=300, blank=True, default="")
    brief = models.TextField(max_length=5000, blank=True, default="")
    audience = models.CharField(max_length=300, blank=True, default="")
    reference_url = models.URLField(max_length=500, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class CampaignMessage(SoftDeleteModel):
    """The team's own chat about a campaign (D-169). Never shown to the client, in the portal or on a link."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name="messages")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    body = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)
    edited_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"Team chat of campaign {self.campaign_id}"
