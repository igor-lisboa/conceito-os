"""Persistence models (database tables). They are NOT the domain model.

The domain works with `apps.production.domain.content.Content`. The adapter in
production/adapters/django_repository.py translates between the two. Keeping
them apart lets the domain change without a migration, and the tables change
without touching the rules.
"""

from django.conf import settings
from django.db import models

from apps.core.choices import translated_choices
from apps.core.models import SoftDeleteModel, UUIDModel

from .domain.board import ColumnKind
from .domain.content import (
    ApprovalDecision,
    ApprovalMethod,
    ApprovalStage,
    ContentFormat,
    Network,
    network_formats_in_order,
)
from .domain.states import ContentState
from .stage_look import stage_class


class BoardColumn(UUIDModel):
    """One column of an organization's board (PRO-026 to PRO-028). Standard columns have a standard_key;
    columns the agency adds have a name typed by the agency and are always work columns (G-02).

    Archived columns (archived_at set) are kept for history; their cards go to Unset.
    """

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="board_columns")
    standard_key = models.CharField(max_length=30, blank=True, default="")
    name = models.CharField(max_length=60, blank=True, default="")
    kind = models.CharField(max_length=20, choices=translated_choices(ColumnKind))
    position = models.PositiveSmallIntegerField(default=0)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["position"]
        indexes = [models.Index(fields=["organization", "position"], name="board_col_org_pos_idx")]

    def __str__(self):
        return self.name or self.standard_key


def formats_as_text(formats_by_network):
    """One line that says which network each format belongs to (PRO-047, D-170)."""
    networks, formats = dict(translated_choices(Network)), dict(translated_choices(ContentFormat))
    return " · ".join(
        f"{networks.get(code, code)}: {', '.join(str(formats.get(item, item)) for item in chosen)}"
        for code, chosen in formats_by_network.items() if chosen
    )


def accounts_as_text(network_accounts, client):
    """One line that says to which account of each network the post goes: "Instagram: @a, @b" (PRO-061)."""
    return handles_as_text(account_handles(network_accounts, client))


def account_handles(network_accounts, client):
    """{network code: [handles]} of the chosen accounts, with their handles of today."""
    if not network_accounts:
        return {}
    handles = {str(account.pk): account.handle for account in client.network_handles.all()}
    named = {
        code: [handles[item] for item in chosen if item in handles] for code, chosen in network_accounts.items()
    }
    return {code: chosen for code, chosen in named.items() if chosen}


def handles_as_text(handles_by_network):
    networks = dict(translated_choices(Network))
    return " · ".join(
        f"{networks.get(code, code)}: {', '.join('@' + handle for handle in chosen)}"
        for code, chosen in handles_by_network.items()
    )


class ContentItem(SoftDeleteModel):
    # DAT-007: a deleted piece is kept (deleted_at) and hidden from every screen; its open tasks are canceled.
    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    client = models.ForeignKey("clients.Client", on_delete=models.CASCADE, related_name="content_items")
    # Optional; must belong to the same client (checked by the service). Soft deleted campaigns stay linked.
    campaign = models.ForeignKey(
        "clients.Campaign", null=True, blank=True, on_delete=models.PROTECT, related_name="content_items"
    )
    # The people responsible for the post; at least one, all notified (PRO-049). Replaces the single owner.
    assignees = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="assigned_content")
    title = models.CharField(max_length=160)
    # The networks are in ContentNetwork (PRO-046). The formats of each one are in network_formats (PRO-047, D-170):
    # {"instagram": ["static", "reels"]}. content_format is the first of them; posts from before D-170 have only it.
    content_format = models.CharField(max_length=20, choices=translated_choices(ContentFormat))
    network_formats = models.JSONField(default=dict, blank=True)
    # Where it will be published: {"instagram": [ids of ClientNetworkHandle]} (PRO-061, D-186).
    network_accounts = models.JSONField(default=dict, blank=True)
    # Internal only: never shown to the client (PRO-048, PRO-052).
    card_text = models.TextField(blank=True)
    art_reference = models.CharField(max_length=500, blank=True)
    state = models.CharField(max_length=30, choices=translated_choices(ContentState), default=ContentState.DRAFT.value)
    # Copied from the client when the piece is created, so later changes to the
    # client do not silently change the rules of content already in progress.
    client_approval_required = models.BooleanField(default=True)
    # The date the team plans to publish. Editable until the client sees the piece (PRO-016).
    planned_for = models.DateTimeField(null=True, blank=True)
    scheduled_for = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    published_url = models.URLField(max_length=500, blank=True)
    # {id of ClientNetworkHandle: link}: the proof of each account (PRO-062). published_url is the first of them.
    published_links = models.JSONField(default=dict, blank=True)
    # The board column the card is in. Null means Unset (its column was removed, PRO-030). DLV-030.
    column = models.ForeignKey(
        "BoardColumn", null=True, blank=True, on_delete=models.SET_NULL, related_name="items"
    )
    # How the piece was published. Only "manual" until the network integrations exist (INT-010).
    publish_method = models.CharField(max_length=20, blank=True)
    failure_reason = models.TextField(blank=True)
    # Who deleted the post (D-137): shown on the Deleted page. Empty while the post is live.
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", editable=False,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]
        # The list, calendar and board filter by organization, client and state (load, NFR-030).
        indexes = [
            models.Index(fields=["organization", "client"], name="content_org_client_idx"),
            models.Index(fields=["organization", "state"], name="content_org_state_idx"),
        ]

    def __str__(self):
        return self.title

    @property
    def stage_class(self):
        """The CSS class with the colour of this post's stage (DSG-016)."""
        return stage_class(self.state)

    @property
    def networks_display(self):
        """The networks as one line, e.g. "Instagram, TikTok" (PRO-046)."""
        return ", ".join(network.get_network_display() for network in self.networks.all())

    @property
    def formats_by_network(self):
        """{network code: [format codes]}, also for a post from before D-170."""
        networks = [Network(network.network) for network in self.networks.all()]
        return network_formats_in_order(networks, self.network_formats, self.content_format)

    @property
    def formats_display(self):
        """The formats with their network, e.g. "Instagram: Static, Reels · Facebook: Static" (PRO-047)."""
        return formats_as_text(self.formats_by_network)

    @property
    def publish_accounts(self):
        """[(account id, "Instagram: @padaria")] of every account the post goes to (PRO-061)."""
        handles = {str(account.pk): account.handle for account in self.client.network_handles.all()}
        networks = dict(translated_choices(Network))
        return [
            (account, f"{networks.get(code, code)}: @{handles[account]}")
            for code, chosen in self.network_accounts.items() for account in chosen if account in handles
        ]

    @property
    def link_accounts(self):
        """The accounts that each need their own link when the post is published: none when one link is enough."""
        accounts = self.publish_accounts
        return accounts if len(accounts) > 1 else []

    @property
    def published_places(self):
        """[(account label or "", link)] of a published post. One from before PRO-062 has a single link."""
        labels = dict(self.publish_accounts)
        if self.published_links:
            return [(labels.get(account, ""), link) for account, link in self.published_links.items()]
        return [("", self.published_url)] if self.published_url else []

    @property
    def format_names(self):
        """Each format once, without its network: short enough for a board card (PRO-053)."""
        labels = dict(translated_choices(ContentFormat))
        codes = dict.fromkeys(code for chosen in self.formats_by_network.values() for code in chosen)
        return ", ".join(str(labels.get(code, code)) for code in codes)

    @property
    def accounts_display(self):
        """The accounts it will be published to, or an empty string (PRO-061)."""
        return accounts_as_text(self.network_accounts, self.client)


class ContentNetwork(UUIDModel):
    """One network a post goes to (PRO-046). A post has at least one; one approval covers all of them."""

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    content = models.ForeignKey(ContentItem, on_delete=models.CASCADE, related_name="networks")
    network = models.CharField(max_length=20, choices=translated_choices(Network))

    class Meta:
        ordering = ["network"]
        constraints = [
            models.UniqueConstraint(fields=["content", "network"], name="unique_network_per_content"),
        ]

    def __str__(self):
        return f"{self.content} · {self.network}"


class ContentVersion(UUIDModel):
    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    content = models.ForeignKey(ContentItem, on_delete=models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField()
    caption = models.TextField(blank=True)
    cta = models.CharField(max_length=200, blank=True)
    script = models.TextField(blank=True)
    media_url = models.URLField(max_length=500, blank=True)
    # What the client saw in this version (PRO-051, PRO-052). Networks are comma-separated codes.
    title = models.CharField(max_length=160, blank=True)
    content_format = models.CharField(max_length=20, blank=True)
    networks = models.CharField(max_length=200, blank=True)
    network_formats = models.JSONField(default=dict, blank=True)
    # Where it will be published: {"instagram": [ids of ClientNetworkHandle]} (PRO-061, D-186).
    network_accounts = models.JSONField(default=dict, blank=True)
    # Their handles when the version was made: an account renamed later does not change what the client approved.
    account_handles = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["number"]
        constraints = [
            models.UniqueConstraint(fields=["content", "number"], name="unique_version_number_per_content"),
        ]

    def __str__(self):
        return f"{self.content} v{self.number}"

    @property
    def formats_by_network(self):
        """{network code: [format codes]} of this version, also for one from before D-170."""
        networks = [Network(code) for code in self.networks.split(",") if code]
        return network_formats_in_order(networks, self.network_formats, self.content_format)

    @property
    def formats_display(self):
        return formats_as_text(self.formats_by_network)

    @property
    def accounts_display(self):
        """The accounts it will be published to, or an empty string (PRO-061)."""
        if self.account_handles:
            return handles_as_text(self.account_handles)
        return accounts_as_text(self.network_accounts, self.content.client)


class Approval(UUIDModel):
    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    content = models.ForeignKey(ContentItem, on_delete=models.CASCADE, related_name="approvals")
    version = models.ForeignKey(ContentVersion, on_delete=models.CASCADE, related_name="approvals")
    stage = models.CharField(max_length=20, choices=translated_choices(ApprovalStage))
    decision = models.CharField(max_length=30, choices=translated_choices(ApprovalDecision))
    comment = models.TextField(blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    # How it was given (PRO-043). A manual approval records the team member in recorded_by (DLV-034).
    method = models.CharField(
        max_length=20, choices=translated_choices(ApprovalMethod), default=ApprovalMethod.PORTAL.value
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # Evidence of a decision through an approval link (POR-017, SEC-021). Kept with the approval.
    approval_link = models.ForeignKey(
        "portal.ApprovalLink", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    typed_name = models.CharField(max_length=160, blank=True, default="")
    ip_address = models.CharField(max_length=45, blank=True, default="")
    user_agent = models.CharField(max_length=300, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{ApprovalStage(self.stage).label}: {ApprovalDecision(self.decision).label} (v{self.version.number})"


class ApprovalView(UUIDModel):
    """One reading of a post by a client person, signed in or through the approval link (POR-027, PRO-045).
    Append-only (DAT-015); post_views.py writes and reads the rows.

    The team's "who saw" is the first and last open of each person for the current version.
    """

    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    content = models.ForeignKey(ContentItem, on_delete=models.CASCADE, related_name="approval_views")
    version = models.ForeignKey(ContentVersion, on_delete=models.CASCADE, related_name="approval_views")
    viewer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    # A visitor of the approval link has no account: the link, and the name typed there, if any.
    approval_link = models.ForeignKey(
        "portal.ApprovalLink", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    typed_name = models.CharField(max_length=160, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]


class CommentKind(models.TextChoices):
    # Internal notes: team only, never in the portal or on the link (D-63, PRO-050).
    NOTE = "note", "Internal note"
    # The post chat (D-63, POR-024): client and team both write; the client sees it.
    CHAT = "chat", "Chat"


class Comment(SoftDeleteModel):
    organization = models.ForeignKey("accounts.Organization", on_delete=models.CASCADE, related_name="+")
    content = models.ForeignKey("production.ContentItem", on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    body = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)
    # Set when the author edits the comment, so readers can see it changed (TD-S13, PROPOSAL).
    edited_at = models.DateTimeField(null=True, blank=True)
    kind = models.CharField(max_length=10, choices=CommentKind.choices, default=CommentKind.NOTE)
    # A chat message written through an approval link has no account: the typed name and the link are kept
    # instead, and it is shown with the label "via link" (POR-025).
    typed_name = models.CharField(max_length=160, blank=True, default="")
    approval_link = models.ForeignKey(
        "portal.ApprovalLink", null=True, blank=True, on_delete=models.PROTECT, related_name="+",
    )

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"Comment on {self.content_id}"
