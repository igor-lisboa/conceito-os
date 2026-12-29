from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from apps.core.choices import translated_choices
from apps.core.countries import COUNTRIES
from apps.core.currency import Currency
from apps.core.numbers import parse_money
from apps.core.phone import PhoneField
from apps.production.domain.content import CLIENT_APPROVAL_ANY, CLIENT_APPROVAL_MINIMUM

from .models import APPROVAL_MODE_CHOICES, BrandAsset, Campaign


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
    phone = PhoneField(label=_("Phone"))  # country selector first, then the number (UXC-02)
    niche = forms.CharField(required=False, max_length=120, label=_("Niche"))
    company_name = forms.CharField(required=False, max_length=120, label=_("Company name"))
    legal_name = forms.CharField(required=False, max_length=150, label=_("Legal name"))
    # The company's country (Igor, 2026-12-28): the document mask is the CNPJ only for Brazil; any other is free text.
    country = forms.ChoiceField(
        label=_("Country"),
        choices=[(iso, name) for iso, _dial, name in COUNTRIES],
        initial="BR",
        required=False,  # empty means Brazil, as before this field existed
        widget=forms.Select(attrs={
            "data-country-picker": "",
            "data-picker-sort": "",
            "data-picker-search": _("Search a country"),
            "data-country-no-results": _("No country found. Try the name."),
            "aria-label": _("Country"),
        }),
    )
    cnpj = forms.CharField(
        required=False,
        max_length=18,
        label=_("Company document"),
        help_text=_("For a Brazilian company, the CNPJ. For another country, any document number."),
        widget=forms.TextInput(
            attrs={
                "data-mask": "cnpj",
                "data-mask-country": "country",
                "data-mask-country-value": "BR",
                "inputmode": "text",
                "placeholder": _("Ex: 12.345.678/0001-90"),
            }
        ),
    )
    address = forms.CharField(required=False, max_length=255, label=_("Address"))
    postal_code = forms.CharField(
        required=False,
        max_length=20,
        label=_("Postal code"),
        widget=forms.TextInput(attrs={"placeholder": _("Ex: 01310-100 or SW1A 1AA")}),
    )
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
    approval_without_login = forms.BooleanField(
        required=False,
        label=_("Allow approval without login"),
        help_text=_("While this is on, one approval decides and the rule is fixed at one approval."),
    )
    link_expires = forms.BooleanField(required=False, initial=True, label=_("Approval link expires"))
    link_valid_days = forms.IntegerField(
        required=False,
        initial=30,
        min_value=1,
        max_value=365,
        label=_("Days the link is valid"),
        help_text=_("From 1 to 365 days. Default 30."),
    )

    def __init__(self, *args, approver_count=0, **kwargs):
        super().__init__(*args, **kwargs)
        # The number runs from 1 to the people with access to the client (CLI-010). Nobody yet: no maximum here,
        # and the service refuses the setting with a message that says to add people first.
        self.fields["approval_minimum"] = _minimum_field(approver_count)
        # "How many people" sits right after "Who must approve", so the group that hides with the rule
        # holds only those two rows; the without-login switch and the link options stay visible (UXC-06).
        names = [name for name in self.fields if name != "approval_minimum"]
        names.insert(names.index("approval_mode") + 1, "approval_minimum")
        self.order_fields(names)

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("client_approval_required") and cleaned.get("approval_without_login"):
            # One approval decides, so the rule is fixed and the number is not checked (CLI-018).
            cleaned["approval_mode"] = CLIENT_APPROVAL_ANY
            self._errors.pop("approval_minimum", None)
        if cleaned.get("link_expires") and cleaned.get("link_valid_days") is None:
            self.add_error("link_valid_days", _("Enter how many days the link is valid, from 1 to 365."))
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
        fields = ["name", "starts_on", "ends_on", "objective", "brief", "audience", "reference_url"]
        labels = {
            "name": _("Name"),
            "starts_on": _("Starts on"),
            "ends_on": _("Ends on"),
            "objective": _("Objective"),
            "brief": _("Campaign brief"),
            "audience": _("Audience"),
            "reference_url": _("Reference link"),
        }
        help_texts = {
            "ends_on": _("Leave empty for a campaign with no end date."),
            "objective": _("What this campaign should achieve."),
            "brief": _("The themes, messages and materials the team will work on."),
            "reference_url": _("Optional. A folder, a document or a moodboard."),
        }
        widgets = {
            "brief": forms.Textarea(attrs={"rows": 6}),
            "starts_on": forms.DateInput(attrs={"type": "date"}),
            "ends_on": forms.DateInput(attrs={"type": "date"}),
        }

    def clean(self):
        cleaned = super().clean()
        starts, ends = cleaned.get("starts_on"), cleaned.get("ends_on")
        if starts and ends and ends < starts:
            raise forms.ValidationError(_("The end date cannot be before the start date."))
        return cleaned


class ClientNetworksForm(forms.Form):
    """The Social networks tab (CLI-016, CLI-027): any number of accounts per network. No passwords, ever.

    Each account is a pair of inputs, `<network>_id` and `<network>_handle`, repeated as many times as needed.
    """

    HANDLE_MAX_LENGTH = 60

    def __init__(self, *args, networks=(), accounts=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.networks = networks
        self.saved = accounts or {}

    def _typed(self, code):
        handles = self.data.getlist(f"{code}_handle")
        ids = self.data.getlist(f"{code}_id")
        ids += [""] * (len(handles) - len(ids))  # a new account may come without an id
        return list(zip(ids, (handle.strip() for handle in handles), strict=False))

    def clean(self):
        cleaned = super().clean()
        cleaned["accounts"] = {code: self._typed(code) for code, _label in self.networks}
        for pairs in cleaned["accounts"].values():
            if any(len(handle) > self.HANDLE_MAX_LENGTH for _id, handle in pairs):
                raise forms.ValidationError(_("A handle has up to 60 characters."))
        return cleaned

    def groups(self):
        """One group per network, with its accounts. What was typed stays after an error."""
        for code, label in self.networks:
            pairs = self._typed(code) if self.is_bound else self.saved.get(code, [])
            yield {"code": code, "label": label, "accounts": [pair for pair in pairs if pair[1]]}


class ClientAdministrativeForm(forms.Form):
    """The Administrative tab (CLI-017). Owner only: the view and the service both check it."""

    plan = forms.CharField(required=False, max_length=60, label=_("Contracted plan"))
    monthly_fee = forms.CharField(
        required=False,
        max_length=20,
        label=_("Monthly fee"),
        widget=forms.TextInput(
            attrs={"data-mask": "money", "inputmode": "decimal", "placeholder": _("Ex: 1.500,00")}
        ),
        help_text=_("Leave empty if there is no fee yet."),
    )
    fee_currency = forms.ChoiceField(required=False, label=_("Fee currency"), choices=translated_choices(Currency))
    starts_on = forms.DateField(
        required=False,
        label=_("Start date"),
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    contract_months = forms.IntegerField(required=False, min_value=1, label=_("Contract period (months)"))
    due_day = forms.IntegerField(
        required=False,
        min_value=1,
        max_value=31,
        label=_("Due day"),
        help_text=_("Day of the month the fee is due."),
    )
    contract = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 2}),
        label=_("Contract"),
        help_text=_("A link to the contract, or a short description."),
    )
    admin_notes = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 3}), label=_("Notes"))
    fee_effective_month = forms.DateField(
        required=False,
        input_formats=["%Y-%m", "%Y-%m-%d"],
        label=_("Fee changes from (month)"),
        widget=forms.DateInput(attrs={"type": "month"}),
        help_text=_(
            "Needed when the fee, its currency or the due day changes. "
            "Pending entries from this month take the new values."
        ),
    )
    active = forms.BooleanField(
        required=False,
        initial=True,
        label=_("Active client"),
        help_text=_("Turning this off archives the client. Nothing is deleted, and it can be turned back on."),
    )
    fee_on_inactive = forms.ChoiceField(
        required=False,
        choices=[
            ("", _("Choose when the client is set inactive")),
            ("keep", _("Keep the future fee entries")),
            ("remove", _("Remove the future pending fee entries")),
        ],
        label=_("Future fee entries"),
        help_text=_(
            "Asked when the client is set inactive and has future pending fee entries. "
            "Paid entries are never removed."
        ),
    )

    def __init__(self, *args, currencies=None, saved_currency=Currency.BRL.value, **kwargs):
        super().__init__(*args, **kwargs)
        self.saved_currency = saved_currency
        if currencies:  # the company's currencies, plus the one the fee already has; a new fee starts in the first
            self.fields["fee_currency"].choices = currencies
            self.fields["fee_currency"].initial = currencies[0][0]

    def clean_fee_currency(self):
        """Left out, or with no fee to put it on, the currency stays as it is."""
        if self.cleaned_data.get("monthly_fee") is None:
            return self.saved_currency
        return self.cleaned_data["fee_currency"] or self.saved_currency

    def clean_monthly_fee(self):
        raw = self.cleaned_data["monthly_fee"].strip()
        if not raw:
            return None
        try:
            amount = parse_money(raw)
        except ValueError:
            raise ValidationError(_("Enter an amount such as 1.500,00.")) from None
        if amount < Decimal("0"):
            raise ValidationError(_("Enter an amount of 0 or more."))
        if amount >= Decimal("10000000000"):
            raise ValidationError(_("Enter an amount with at most 10 digits before the decimal point."))
        return amount
