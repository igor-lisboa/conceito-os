import datetime as dt

from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Exists, OuterRef, Q, Subquery, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import Membership
from apps.accounts.roles import Role
from apps.clients.campaigns import selectable_campaigns
from apps.clients.models import ClientNetworkHandle
from apps.clients.queries import visible_clients
from apps.core.choices import translated_choices
from apps.core.date_inputs import DayInput

from .domain.content import (
    ALLOWED_FORMATS,
    ApprovalDecision,
    ApprovalStage,
    ContentFormat,
    Network,
    network_formats_in_order,
)
from .domain.states import ContentState
from .models import Approval, ContentVersion

User = get_user_model()


def team_people(organization):
    """The people of this organization's team, for an "Assignee" filter (tenant isolation; no end clients)."""
    team = Membership.objects.filter(organization=organization).exclude(role=Role.CLIENT)
    return User.objects.filter(id__in=team.values("user_id"))


def format_values(formats_by_network):
    """The stored formats as the values of the `formats` field: ["instagram:static", "facebook:story"]."""
    return [f"{network}:{item}" for network, formats in formats_by_network.items() for item in formats]


class NetworkFormatsForm(forms.Form):
    """The networks of a post and, for each one, its formats (PRO-046, PRO-047, PRO-056, D-170).

    Each network lists only the formats it allows. Without JavaScript every network's list is on the page, and the
    formats of a network that is not chosen are ignored.
    """

    # Several networks, one approval for all of them (PRO-046). Chips work without JavaScript.
    networks = forms.MultipleChoiceField(
        label=_("Networks"),
        choices=translated_choices(Network),
        widget=forms.CheckboxSelectMultiple,
        error_messages={"required": _("Choose at least one network.")},
    )
    formats = forms.MultipleChoiceField(
        label=_("Formats"), required=False, widget=forms.CheckboxSelectMultiple,
        help_text=_("Choose the formats of each network. You can choose more than one."),
        choices=[
            (f"{network.value}:{item.value}", item.label)
            for network in Network for item in ContentFormat if item in ALLOWED_FORMATS[network]
        ],
    )
    # Where it will be published (PRO-061, D-186). A client may have several accounts on one network.
    accounts = forms.MultipleChoiceField(
        label=_("Accounts"), required=False, widget=forms.CheckboxSelectMultiple,
        error_messages={"invalid_choice": _("Choose accounts of this client only.")},
    )

    def set_accounts(self, rows):
        """The accounts the form may offer. Each one shows only with its client and its network."""
        self.account_rows = list(rows)
        self.fields["accounts"].choices = [(str(row.pk), f"@{row.handle}") for row in self.account_rows]

    def account_client_id(self):
        """The client whose accounts count: the one chosen in the form."""
        client = self.cleaned_data.get("client")
        return client.pk if client else None

    def accounts_optional_for(self, network):
        """True when a network with several accounts may be saved without a choice."""
        return False

    def _clean_accounts(self, networks):
        """{network: [account ids]}. The only account is chosen by itself; with several, someone chooses."""
        ticked = set(self.cleaned_data.get("accounts") or [])
        client_id = self.account_client_id()
        result, missing = {}, []
        for network in networks:
            offered = [
                row for row in self.account_rows if row.client_id == client_id and row.network == network.value
            ]
            chosen = [str(row.pk) for row in offered if str(row.pk) in ticked]
            if not chosen and not self.accounts_optional_for(network.value):
                if len(offered) == 1:
                    chosen = [str(offered[0].pk)]
                elif offered:
                    missing.append(network.label)
            if chosen:
                result[network.value] = chosen
        if missing:
            self.add_error("accounts", gettext("Choose the account to publish on: %(networks)s.") % {
                "networks": ", ".join(missing),
            })
        return result

    def format_groups(self):
        """The account and format chips under the network they belong to, for the template."""
        ticked_accounts = {str(value) for value in self["accounts"].value() or []}
        chosen = set(self["networks"].value() or [])
        ticked = set(self["formats"].value() or [])
        format_labels = dict(translated_choices(ContentFormat))
        return [
            {
                "code": network.value,
                "label": network.label,
                "chosen": network.value in chosen,
                "accounts": [
                    {
                        "value": str(row.pk),
                        "label": f"@{row.handle}",
                        "client_id": str(row.client_id),
                        "client_name": row.client.name,
                        "checked": str(row.pk) in ticked_accounts,
                    }
                    for row in self.account_rows if row.network == network.value
                ],
                "formats": [
                    {
                        "value": f"{network.value}:{item.value}",
                        "label": format_labels[item.value],
                        "checked": f"{network.value}:{item.value}" in ticked,
                    }
                    for item in ContentFormat if item in ALLOWED_FORMATS[network]
                ],
            }
            for network in Network
        ]

    def clean(self):
        data = super().clean()
        networks = [Network(code) for code in data.get("networks") or []]
        ticked = {}
        for value in data.get("formats") or []:
            network, _colon, item = value.partition(":")
            ticked.setdefault(network, []).append(item)
        by_network = {network.value: ticked.get(network.value, []) for network in networks}
        data["network_formats"] = network_formats_in_order(networks, by_network)
        data["network_accounts"] = self._clean_accounts(networks)
        missing = [Network(code).label for code, formats in data["network_formats"].items() if not formats]
        if missing and "formats" not in self.errors:
            self.add_error("formats", gettext("Choose at least one format for: %(networks)s.") % {
                "networks": ", ".join(missing),
            })
        return data


class ContentVersionForm(forms.Form):
    """The text and media of one version. Used for new versions and inside ContentForm."""

    caption = forms.CharField(
        label=_("Caption"),
        required=False,
        widget=forms.Textarea(attrs={
            "rows": 4,
            "data-counter": "true",
            "data-counter-one": _("1 character"),
            "data-counter-other": _("__COUNT__ characters"),
        }),
    )
    cta = forms.CharField(label=_("Call to action (CTA)"), max_length=200, required=False)
    script = forms.CharField(label=_("Script"), widget=forms.Textarea(attrs={"rows": 4}), required=False)
    # Optional on purpose: a piece can be created before its media link exists.
    media_url = forms.URLField(label=_("Media link (optional)"), max_length=500, required=False)


class ContentForm(NetworkFormatsForm, ContentVersionForm):
    """Creates a piece together with its first version."""

    field_order = [
        "client", "title", "planned_for", "networks", "formats", "assignees",
        "campaign", "card_text", "art_reference", "caption", "cta", "script", "media_url",
    ]

    client = forms.ModelChoiceField(queryset=None, label=_("Client"), empty_label=_("Choose a client"))
    title = forms.CharField(label=_("Title"), max_length=160)
    # Required when the piece is created (PRO-015, D-58). Changes later need a reason on the piece page.
    planned_for = forms.DateTimeField(
        label=_("Planned date"),
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )
    # At least one person, several allowed, all notified (PRO-049).
    assignees = forms.ModelMultipleChoiceField(
        label=_("Assignees"),
        queryset=None,
        widget=forms.CheckboxSelectMultiple,
        error_messages={"required": _("Choose at least one person responsible.")},
    )
    campaign = forms.ModelChoiceField(
        queryset=None, label=_("Campaign"), required=False, empty_label=_("No campaign"),
        help_text=_("Optional. Must be a campaign of the chosen client."),
    )
    # Internal only: never shown to the client (PRO-048, PRO-052).
    card_text = forms.CharField(
        label=_("Card text"), widget=forms.Textarea(attrs={"rows": 3}), required=False,
        help_text=_("Internal, never shown to the client."),
    )
    art_reference = forms.CharField(
        label=_("Art reference"), max_length=500, required=False,
        help_text=_("Internal, never shown to the client. A link, a Drive folder or a description."),
    )

    def __init__(self, *args, membership, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["client"].queryset = visible_clients(membership)
        self.fields["campaign"].queryset = selectable_campaigns(membership).select_related("client")
        self.set_accounts(
            ClientNetworkHandle.objects.filter(client__in=self.fields["client"].queryset, enabled=True)
            .select_related("client")
        )
        # Several clients in one list: each campaign says whose it is (D-169).
        self.fields["campaign"].label_from_instance = lambda campaign: f"{campaign.client.name} · {campaign.name}"
        # End customers cannot be responsible for content.
        internal = Membership.objects.filter(organization=membership.organization).exclude(role=Role.CLIENT.value)
        self.fields["assignees"].queryset = User.objects.filter(memberships__in=internal).distinct()


class PostInformationForm(NetworkFormatsForm):
    """The Information tab of a post (PRO-050). Client-visible fields and internal fields in one form;
    the view saves them separately, because only client-visible changes make a version (PRO-051)."""

    # PRO-011 (D-122, 2A): the version the person opened. A save made from an older version is refused.
    base_version = forms.IntegerField(required=False, widget=forms.HiddenInput)
    title = forms.CharField(label=_("Title"), max_length=160)
    caption = forms.CharField(
        label=_("Caption"),
        required=False,
        widget=forms.Textarea(attrs={
            "rows": 4,
            "data-counter": "true",
            "data-counter-one": _("1 character"),
            "data-counter-other": _("__COUNT__ characters"),
        }),
    )
    cta = forms.CharField(label=_("Call to action (CTA)"), max_length=200, required=False)
    script = forms.CharField(label=_("Script"), widget=forms.Textarea(attrs={"rows": 4}), required=False)
    assignees = forms.ModelMultipleChoiceField(
        label=_("Assignees"),
        queryset=None,
        widget=forms.CheckboxSelectMultiple,
        error_messages={"required": _("Choose at least one person responsible.")},
    )
    campaign = forms.ModelChoiceField(
        queryset=None, label=_("Campaign"), required=False, empty_label=_("No campaign"),
        help_text=_("Optional. Must be a campaign of the chosen client."),
    )
    card_text = forms.CharField(
        label=_("Card text"), widget=forms.Textarea(attrs={"rows": 3}), required=False,
        help_text=_("Internal, never shown to the client."),
    )
    art_reference = forms.CharField(
        label=_("Art reference"), max_length=500, required=False,
        help_text=_("Internal, never shown to the client. A link, a Drive folder or a description."),
    )

    # What the client sees. Disabled fields keep the saved value, whatever the browser sends.
    SHOWN_TO_THE_CLIENT = ("title", "networks", "formats", "accounts", "caption", "cta", "script")

    def __init__(self, *args, membership, content, locked=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.locked = locked
        for name in self.SHOWN_TO_THE_CLIENT if locked else ():
            self.fields[name].disabled = True
        internal = Membership.objects.filter(organization=membership.organization).exclude(role=Role.CLIENT.value)
        self.fields["assignees"].queryset = User.objects.filter(memberships__in=internal).distinct()
        self.fields["campaign"].queryset = selectable_campaigns(membership, keep=content.campaign_id).filter(
            client_id=content.client_id
        )
        # An account that came off the client stays on the posts that have it, until someone unticks it.
        on_the_post = [item for chosen in content.network_accounts.values() for item in chosen]
        self.content = content
        self.set_accounts(
            ClientNetworkHandle.objects.filter(client_id=content.client_id)
            .filter(Q(enabled=True) | Q(pk__in=on_the_post)).exclude(handle="").select_related("client")
        )

    def account_client_id(self):
        return self.content.client_id

    def accounts_optional_for(self, network):
        """A post from before the accounts were chosen can still be saved: nobody is made to choose for an old
        network, and nothing the client sees changes by itself. A network added now follows the rule."""
        already = {row.network for row in self.content.networks.all()}
        return network in already and not self.content.network_accounts.get(network)


class PostMediaForm(forms.Form):
    """The Media links tab (PRO-050). The link is client-visible, so saving it makes a version."""

    media_url = forms.URLField(label=_("Media link (optional)"), max_length=500, required=False)


class ManualApprovalForm(forms.Form):
    """An approval the client gave outside the platform, recorded by the team (DLV-035, PRO-039)."""

    approvers = forms.MultipleChoiceField(label=_("Approved by"), choices=[])
    reason = forms.CharField(
        label=_("Where the approval came from"), widget=forms.Textarea(attrs={"rows": 2}), max_length=500,
    )

    def __init__(self, *args, approver_choices=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["approvers"].choices = [(str(pk), email) for pk, email in approver_choices]


class PublishedLinksForm(forms.Form):
    """The link to the published post: one field, or one per account when the post has several (PRO-062, D-193)."""

    link = forms.URLField(label=_("Link to the published post"), max_length=500, required=False)

    def __init__(self, *args, link_accounts=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.link_names = {f"link_{account}": account for account, _label in link_accounts}
        for account, label in link_accounts:
            self.fields[f"link_{account}"] = forms.URLField(label=label, max_length=500, required=False)

    def link_fields(self):
        """The fields a page shows: the single link, or the one of each account."""
        return [self[name] for name in self.link_names] or [self["link"]]

    def clean(self):
        data = super().clean()
        data["links"] = {account: data[name] for name, account in self.link_names.items() if data.get(name)}
        return data


class ContentActionForm(PublishedLinksForm):
    """Extra input some actions need: a comment or reason, a publishing date, or the link of the post."""

    comment = forms.CharField(label=_("Comment"), widget=forms.Textarea(attrs={"rows": 2}), required=False)
    scheduled_for = forms.DateTimeField(
        label=_("Publish on"),
        required=False,
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )


class BoardMoveForm(PublishedLinksForm):
    """A drop on the board (DLV-034). The fields a column asks for are checked by the service, not here."""

    column = forms.CharField(label=_("Column"), max_length=64)
    reason = forms.CharField(label=_("Reason"), widget=forms.Textarea(attrs={"rows": 2}), required=False)
    scheduled_for = forms.DateTimeField(
        label=_("Publish on"),
        required=False,
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )
    approvers = forms.MultipleChoiceField(label=_("Approved by"), required=False, choices=[])
    confirmed = forms.BooleanField(label=_("Confirm the change"), required=False)

    def __init__(self, *args, approver_choices=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["approvers"].choices = [(str(pk), email) for pk, email in approver_choices]


class PlannedDateForm(forms.Form):
    """A new planned date. The reason is required, because the change is recorded (PRO-015)."""

    planned_for = forms.DateTimeField(
        label=_("Planned date"),
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )
    reason = forms.CharField(label=_("Reason for the change"), widget=forms.Textarea(attrs={"rows": 2}))


class ContentListFilterForm(forms.Form):
    """Filters for the content list. The URL keeps them; an empty field is no filter.

    The date is the scheduled date, or the planned date when nothing is scheduled yet.
    "Client approval" is about the current version only: a new version needs a new approval.
    """

    state = forms.ChoiceField(
        label=_("Stage"),
        required=False,
        choices=[("", _("All stages")), *translated_choices(ContentState)],
    )
    client = forms.ModelChoiceField(label=_("Client"), queryset=None, required=False, empty_label=_("All clients"))
    network = forms.ChoiceField(label=_("Network"), choices=[], required=False)
    assignee = forms.ModelChoiceField(label=_("Assignee"), queryset=None, required=False, empty_label=_("Everyone"))
    campaign = forms.ModelChoiceField(label=_("Campaign"), queryset=None, required=False, empty_label=_("All"))
    date_from = forms.DateField(
        label=_("Date from"), required=False, widget=DayInput()
    )
    date_to = forms.DateField(label=_("Date to"), required=False, widget=DayInput())
    client_approval = forms.ChoiceField(
        label=_("Client approval"),
        required=False,
        choices=[
            ("", _("All")),
            ("waiting", _("Waiting for client")),
            ("approved", _("Approved by client")),
            ("not_required", _("Not required")),
        ],
    )

    def __init__(self, *args, membership, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["client"].queryset = visible_clients(membership)
        # The same filters as the board, so the switch between the two keeps them (NAV-029).
        self.fields["network"].choices = [("", _("All")), *translated_choices(Network)]
        self.fields["assignee"].queryset = team_people(membership.organization)
        self.fields["campaign"].queryset = selectable_campaigns(membership)

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("date_from"), cleaned.get("date_to")
        if start and end and end < start:
            raise forms.ValidationError(_("The end date comes before the start date."))
        return cleaned

    @property
    def active(self):
        return any(self.data.get(name) for name in self.fields)

    def apply(self, queryset):
        """Apply the valid filters. Returns the queryset unchanged when the form has errors."""
        if not self.is_valid():
            return queryset
        values = self.cleaned_data
        if values.get("state"):
            queryset = queryset.filter(state=values["state"])
        if values.get("client"):
            queryset = queryset.filter(client=values["client"])
        if values.get("network"):
            queryset = queryset.filter(networks__network=values["network"])
        if values.get("assignee"):
            queryset = queryset.filter(assignees=values["assignee"])
        if values.get("campaign"):
            queryset = queryset.filter(campaign=values["campaign"])
        if values.get("date_from") or values.get("date_to"):
            queryset = queryset.annotate(when=Coalesce("scheduled_for", "planned_for"))
            if values.get("date_from"):
                start = timezone.make_aware(dt.datetime.combine(values["date_from"], dt.time.min))
                queryset = queryset.filter(when__gte=start)
            if values.get("date_to"):
                end = timezone.make_aware(dt.datetime.combine(values["date_to"] + dt.timedelta(days=1), dt.time.min))
                queryset = queryset.filter(when__lt=end)
        approval = values.get("client_approval")
        if approval == "waiting":
            queryset = queryset.filter(state=ContentState.CLIENT_REVIEW.value)
        elif approval == "approved":
            queryset = queryset.filter(client_approved=True)
        elif approval == "not_required":
            queryset = queryset.filter(client_approval_required=False)
        return queryset


def with_client_approval(queryset):
    """Annotate `client_approved`: the client approved the piece's latest version and the approval still
    counts (PRO-007, PRO-024). An approval removed by the team stops counting from that moment."""
    latest_version = ContentVersion.objects.filter(content=OuterRef("content")).order_by("-number").values("pk")[:1]
    removed_at = (
        Approval.objects.filter(
            content=OuterRef("pk"),
            stage=ApprovalStage.CLIENT.value,
            decision=ApprovalDecision.APPROVAL_REMOVED.value,
            version_id=Subquery(latest_version),
        )
        .order_by("-created_at")
        .values("created_at")[:1]
    )
    queryset = queryset.annotate(client_approval_removed_at=Subquery(removed_at))
    approved = Approval.objects.filter(
        content=OuterRef("pk"),
        stage=ApprovalStage.CLIENT.value,
        decision=ApprovalDecision.APPROVED.value,
        version_id=Subquery(latest_version),
    ).filter(
        created_at__gt=Coalesce(
            OuterRef("client_approval_removed_at"), Value(dt.datetime(1970, 1, 1, tzinfo=dt.UTC))
        )
    )
    return queryset.annotate(client_approved=Exists(approved))
