import datetime as dt

from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Exists, OuterRef, Subquery, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import Membership
from apps.accounts.roles import Role
from apps.clients.queries import visible_clients
from apps.core.choices import translated_choices

from .domain.content import ApprovalDecision, ApprovalStage, Channel, ContentFormat
from .domain.states import ContentState
from .models import Approval, ContentVersion

User = get_user_model()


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


def _visible_campaigns(membership):
    """Campaigns of the clients this person can see (SEC-017)."""
    from apps.clients.models import Campaign

    return Campaign.objects.filter(
        organization=membership.organization, client__in=visible_clients(membership)
    )


class ContentForm(ContentVersionForm):
    """Creates a piece together with its first version."""

    field_order = [
        "client", "campaign", "title", "channel", "content_format", "owner", "caption", "cta", "script", "media_url",
    ]

    client = forms.ModelChoiceField(queryset=None, label=_("Client"))
    campaign = forms.ModelChoiceField(
        queryset=None, label=_("Campaign"), required=False,
        help_text=_("Optional. Must be a campaign of the chosen client."),
    )
    title = forms.CharField(label=_("Title"), max_length=160)
    # Chips (DLV-010): radio groups. The first choice is preselected, as the select was before.
    channel = forms.ChoiceField(
        label=_("Channel"),
        choices=translated_choices(Channel),
        initial=Channel.values()[0],
        widget=forms.RadioSelect,
    )
    content_format = forms.ChoiceField(
        label=_("Format"),
        choices=translated_choices(ContentFormat),
        initial=ContentFormat.values()[0],
        widget=forms.RadioSelect,
    )
    owner = forms.ModelChoiceField(
        label=_("Responsible"),
        queryset=None,
        required=False,
        empty_label=_("No one yet"),
        widget=forms.RadioSelect,
    )

    def __init__(self, *args, membership, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["client"].queryset = visible_clients(membership)
        self.fields["campaign"].queryset = _visible_campaigns(membership)
        # End customers cannot be responsible for content.
        internal = Membership.objects.filter(organization=membership.organization).exclude(role=Role.CLIENT.value)
        self.fields["owner"].queryset = User.objects.filter(memberships__in=internal).distinct()
        # Django drops the blank choice for radio groups; the picker needs it for "No one yet".
        self.fields["owner"].empty_label = _("No one yet")


class ContentActionForm(forms.Form):
    """Extra input some actions need: a comment or reason, a publishing date, or the link of the post."""

    comment = forms.CharField(label=_("Comment"), widget=forms.Textarea(attrs={"rows": 2}), required=False)
    link = forms.URLField(label=_("Link to the published post"), max_length=500, required=False)
    scheduled_for = forms.DateTimeField(
        label=_("Publish on"),
        required=False,
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )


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
    client = forms.ModelChoiceField(label=_("Client"), queryset=None, required=False)
    date_from = forms.DateField(
        label=_("Date from"), required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    date_to = forms.DateField(label=_("Date to"), required=False, widget=forms.DateInput(attrs={"type": "date"}))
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
