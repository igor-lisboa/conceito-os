from django import forms
from django.utils.translation import gettext_lazy as _

from apps.production.domain.content import CLIENT_APPROVAL_ANY, CLIENT_APPROVAL_MINIMUM

from .models import APPROVAL_MODE_CHOICES, BrandAsset, Campaign, ClientBriefing


class ClientForm(forms.Form):
    """Plain form on purpose: the service function creates the Client, so the
    business rules stay in one place."""

    name = forms.CharField(max_length=120, label=_("Brand name"))
    email = forms.EmailField(
        required=False,
        max_length=254,
        label=_("Contact email"),
        help_text=_("The brand's own address. The people who approve are added on the client page."),
    )
    contact_name = forms.CharField(required=False, max_length=120, label=_("Contact person"))
    phone = forms.CharField(required=False, max_length=30, label=_("Phone"))
    niche = forms.CharField(required=False, max_length=120, label=_("Niche"))
    logo_url = forms.URLField(
        required=False,
        max_length=500,
        label=_("Logo link"),
        help_text=_("A link to the logo image. The logo file itself is not uploaded here."),
    )
    client_approval_required = forms.BooleanField(
        required=False,
        initial=True,
        label=_("Require client approval before scheduling"),
    )
    approval_mode = forms.ChoiceField(
        label=_("Who must approve"),
        choices=APPROVAL_MODE_CHOICES,
        initial=CLIENT_APPROVAL_ANY,
        required=False,  # empty means "any one person", the default rule
        widget=forms.RadioSelect,
        help_text=_("Applies when client approval is required."),
    )
    def __init__(self, *args, approver_count=0, **kwargs):
        super().__init__(*args, **kwargs)
        # The number runs from 1 to the people with access to the client (CLI-010). Nobody yet: no maximum here,
        # and the service refuses the setting with a message that says to add people first.
        self.fields["approval_minimum"] = _minimum_field(approver_count)

    def clean(self):
        cleaned = super().clean()
        cleaned["approval_mode"] = cleaned.get("approval_mode") or CLIENT_APPROVAL_ANY
        if not cleaned.get("client_approval_required"):
            # Approval is off: the rule fields are hidden, so their values are not checked.
            for field in ("approval_mode", "approval_minimum"):
                self._errors.pop(field, None)
            return cleaned
        if cleaned["approval_mode"] != CLIENT_APPROVAL_MINIMUM:
            # The number is hidden unless "a set number" is chosen, so it must not block the save.
            self._errors.pop("approval_minimum", None)
        elif cleaned.get("approval_minimum") is None and "approval_minimum" not in self._errors:
            self.add_error("approval_minimum", _("Enter how many people must approve."))
        return cleaned


def _minimum_field(approver_count):
    return forms.IntegerField(
        label=_("How many people, at least"),
        required=False,
        initial=1,
        min_value=1,
        max_value=approver_count or None,
        help_text=_("At least 1, and no more than the number of people with access to this client."),
    )


class ClientBriefingForm(forms.ModelForm):
    class Meta:
        model = ClientBriefing
        fields = ["objective", "audience", "tone_of_voice", "competitors", "notes"]
        labels = {
            "objective": _("Objective"),
            "audience": _("Audience"),
            "tone_of_voice": _("Tone of voice"),
            "competitors": _("Competitors"),
            "notes": _("Notes"),
        }
        widgets = {
            "objective": forms.Textarea(attrs={"rows": 3}),
            "audience": forms.Textarea(attrs={"rows": 3}),
            "tone_of_voice": forms.Textarea(attrs={"rows": 3}),
            "competitors": forms.Textarea(attrs={"rows": 3}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }


class BrandAssetForm(forms.ModelForm):
    class Meta:
        model = BrandAsset
        fields = ["title", "kind", "url"]
        labels = {
            "title": _("Title"),
            "kind": _("Kind"),
            "url": _("Link"),
        }


class CampaignForm(forms.ModelForm):
    """A campaign of one client (CAL-001). Dates are optional; the end cannot come before the start."""

    class Meta:
        model = Campaign
        fields = ["name", "starts_on", "ends_on"]
        labels = {"name": _("Name"), "starts_on": _("Starts on"), "ends_on": _("Ends on")}
        widgets = {
            "starts_on": forms.DateInput(attrs={"type": "date"}),
            "ends_on": forms.DateInput(attrs={"type": "date"}),
        }

    def clean(self):
        cleaned = super().clean()
        starts, ends = cleaned.get("starts_on"), cleaned.get("ends_on")
        if starts and ends and ends < starts:
            raise forms.ValidationError(_("The end date cannot be before the start date."))
        return cleaned
