from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.utils.dates import MONTHS
from django.utils.translation import gettext_lazy as _

from apps.clients.queries import visible_clients
from apps.core.choices import translated_choices
from apps.core.countries import COUNTRIES
from apps.core.currency import Currency
from apps.core.phone import PhoneField
from apps.core.timezones import zone_choices, zone_details

from .models import Membership, Organization, User
from .profile import JOB_TITLE_CHOICES, JOB_TITLE_VALUES, validate_birthday
from .roles import Role


# Company and personal time zones: the full IANA list, Brazil first (D-89, AUTH-047).
class TimeZoneSelect(forms.Select):
    """The time zone list. Each option carries what the picker shows and searches: city, country, offset, region."""

    def optgroups(self, name, value, attrs=None):
        self.details = zone_details()  # one read per page, in the page's language
        return super().optgroups(name, value, attrs)

    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex=subindex, attrs=attrs)
        zone = self.details.get(str(value))
        if zone:
            option["attrs"].update({f"data-{key}": zone[key] for key in ("label", "note", "group", "search")})
            if zone["alias"]:
                option["attrs"]["data-alias"] = ""
        return option


def timezone_widget(suggest_browser=False):
    """The time zone picker: the searchable combobox of the country picker (Igor, 2026-12-28). It can also suggest
    the browser's zone on the personal field (AUTH-045, DLV-016)."""
    attrs = {
        "data-country-picker": "",
        "data-country-no-results": _("No time zone found. Try a city or a country."),
        "data-picker-search": _("Search a city or a country"),
        "data-picker-clock": "",  # the time now in each zone
        "data-device-label": _("On this device"),
        "aria-label": _("Time zone"),
        "data-suggest-text": _("Your browser is set to %(zone)s."),
        "data-suggest-button": _("Use this zone"),
    }
    if suggest_browser:
        attrs["data-suggest-browser"] = ""
    return TimeZoneSelect(attrs=attrs)


def personal_timezone_choices():
    """The person's own zone, with a first choice that means "use the company's" (AUTH-045)."""
    return [("", _("Use the company's time zone")), *zone_choices()]


class EmailAuthenticationForm(AuthenticationForm):
    """Login form that asks for an email address. Usernames do not sign in (TD-S5)."""

    username = forms.CharField(label=_("Email"), widget=forms.TextInput(attrs={"autofocus": True}))


class InviteMemberForm(forms.Form):
    email = forms.EmailField(label=_("Email"), max_length=254)
    role = forms.ChoiceField(label=_("Role"), choices=translated_choices(Role))
    clients = forms.ModelMultipleChoiceField(
        label=_("Clients this person can see"),
        queryset=None,
        widget=forms.CheckboxSelectMultiple,
        required=False,
        help_text=_("Owners see every client, so this is only needed for other roles."),
    )

    crm_access = forms.BooleanField(
        label=_("Can manage CRM (account managers)"),
        required=False,
        help_text=_("Leads and proposals. Owners always can."),
    )

    def __init__(self, *args, membership, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["clients"].queryset = visible_clients(membership)


class TeamMemberForm(forms.Form):
    """Edit one person's role, CRM access and clients (owner only). Initial values come from the membership."""

    role = forms.ChoiceField(label=_("Role"), choices=translated_choices(Role))
    clients = forms.ModelMultipleChoiceField(
        label=_("Clients this person can see"),
        queryset=None,
        widget=forms.CheckboxSelectMultiple,
        required=False,
        help_text=_("Owners see every client, so this is only needed for other roles."),
    )
    crm_access = forms.BooleanField(
        label=_("Can manage CRM (account managers)"),
        required=False,
        help_text=_("Leads and proposals. Owners always can."),
    )

    def __init__(self, *args, membership, target, **kwargs):
        super().__init__(*args, **kwargs)
        self.target = target
        self.fields["clients"].queryset = visible_clients(membership)
        if not self.is_bound:
            self.initial.update({
                "role": target.role,
                "crm_access": target.crm_access,
                "clients": [
                    access.client_id
                    for access in target.client_accesses.select_related("client")
                    if access.client.archived_at is None
                ],
            })

class AccountPasswordForm(PasswordChangeForm):
    """Django's change-password form, with the first field named for what it is: the current password."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["old_password"].label = _("Current password")


class AccountProfileForm(forms.ModelForm):
    """The person's own name, email and time zone. Changing the email (the sign-in address) needs the password."""

    timezone = forms.ChoiceField(
        label=_("Time zone"),
        choices=personal_timezone_choices,
        required=False,
        help_text=_("Dates and times are shown in this zone. Leave it empty to use the company's zone."),
        widget=timezone_widget(suggest_browser=True),
    )

    current_password = forms.CharField(
        label=_("Current password"),
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
        required=False,
        help_text=_("Only needed to change your email."),
    )

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "timezone"]
        labels = {"first_name": _("First name"), "last_name": _("Last name"), "email": _("Email")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.initial_email = self.instance.email

    @property
    def email_changing(self):
        """True when the submitted email is different from the saved one: only then is the password asked."""
        submitted = (self.data.get("email") or "").strip().lower() if self.is_bound else ""
        return bool(submitted) and submitted != self.initial_email

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(_("Another account already uses this email."))
        return email

    def clean(self):
        cleaned = super().clean()
        email = cleaned.get("email")
        if email and email != self.initial_email:
            if not self.instance.check_password(cleaned.get("current_password", "")):
                self.add_error("current_password", _("Enter your current password to change your email."))
        return cleaned


class OrganizationCreateForm(forms.Form):
    """A platform administrator creates a company and names its first owner (D-47, option A)."""

    name = forms.CharField(max_length=120, label=_("Company name"))
    timezone = forms.ChoiceField(
        label=_("Time zone"), choices=zone_choices, initial="America/Sao_Paulo", widget=timezone_widget()
    )
    owner_name = forms.CharField(max_length=150, label=_("Owner's name"))
    owner_email = forms.EmailField(
        max_length=254,
        label=_("Owner's email"),
        help_text=_(
            "The owner gets an invitation to set a password. "
            "If this email already has an account, it is added to the company."
        ),
    )


class OrganizationForm(forms.ModelForm):
    """The company settings. The finance fields (Igor, 2026-12-28) are saved by apps/accounts/company_settings.py
    and only for a person who may manage finance; for anyone else they show and cannot change."""

    timezone = forms.ChoiceField(label=_("Time zone"), choices=zone_choices, widget=timezone_widget())
    currencies = forms.MultipleChoiceField(
        label=_("Currencies"),
        choices=translated_choices(Currency),
        widget=forms.CheckboxSelectMultiple,
        required=False,
        error_messages={"required": _("Choose at least one currency.")},
        help_text=_("Choose at least one; several are allowed. Money is shown per currency and never converted."),
    )
    business_day_countries = forms.MultipleChoiceField(
        label=_("Countries for business days"),
        choices=[(code, name) for code, _calling, name in COUNTRIES],
        required=False,
        widget=forms.SelectMultiple(attrs={
            "data-country-multi": "",
            "data-multi-placeholder": _("Search countries"),
            "aria-label": _("Countries for business days"),
        }),
        help_text=_("Their holidays are not business days when a repeat counts business days. "
                    "Leave empty to count Monday to Friday only."),
    )

    class Meta:
        model = Organization
        fields = ["name", "contact_email", "timezone", "task_reminder_days"]
        labels = {
            "name": _("Organization name"),
            "contact_email": _("Contact email for clients"),
            "task_reminder_days": _("Remind about tasks this many days before they are due"),
        }
        help_texts = {
            "contact_email": _(
                "Your clients see it on the Contact page, for a first contact only. "
                "Leave it empty to show only the chat."
            ),
        }

    def __init__(self, *args, can_finance=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.can_finance = can_finance
        self.initial["currencies"] = list(self.instance.currencies or [])
        self.initial["business_day_countries"] = list(self.instance.business_day_countries or [])
        if can_finance:
            self.fields["currencies"].required = True
        else:
            self.fields["currencies"].disabled = True
            self.fields["business_day_countries"].disabled = True


class MembershipProfileForm(forms.ModelForm):
    """A person's profile inside one company (AUTH-037, AUTH-038): job title, birthday, phone, notes.

    Responsibilities are for team roles only (AUTH-037); end clients do not get that field.
    """

    job_title_choice = forms.ChoiceField(
        label=_("Job title"),
        required=False,
        choices=[("", _("Not set")), *[(value, label) for value, label in JOB_TITLE_CHOICES]],
    )
    job_title_other = forms.CharField(label=_("Job title (other)"), max_length=80, required=False)
    # Two dropdowns, day then month name: readable and easy to use on a phone (UXC-34). No year is stored (G-24).
    birthday_day = forms.TypedChoiceField(
        label=_("Birthday: day"),
        required=False,
        coerce=int,
        empty_value=None,
        choices=[("", _("Day")), *[(str(day), str(day)) for day in range(1, 32)]],
        help_text=_("Only the day and the month are stored."),
    )
    birthday_month = forms.TypedChoiceField(
        label=_("Birthday: month"),
        required=False,
        coerce=int,
        empty_value=None,
        choices=[("", _("Month")), *[(str(number), name) for number, name in MONTHS.items()]],
    )
    phone = PhoneField(label=_("Phone"))  # country selector first, then the number (UXC-35)

    # Job title and birthday first, as on the form in the design; the model fields follow.
    field_order = [
        "job_title_choice",
        "job_title_other",
        "birthday_day",
        "birthday_month",
        "phone",
        "responsibilities",
        "notes",
    ]

    class Meta:
        model = Membership
        fields = ["phone", "responsibilities", "notes"]
        labels = {
            "phone": _("Phone"),
            "responsibilities": _("Responsibilities"),
            "notes": _("Notes"),
        }

    def __init__(self, *args, is_team=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.is_team = is_team
        if not is_team:
            self.fields.pop("responsibilities")
            self.fields.pop("job_title_choice")  # a client person types it (AUTH-038)
            self.fields["job_title_other"].label = _("Job title")
        if not self.is_bound and self.instance.pk:
            if not is_team:
                self.initial["job_title_other"] = self.instance.job_title
                return
            known = self.instance.job_title in JOB_TITLE_VALUES
            if known:
                self.initial["job_title_choice"] = self.instance.job_title
            else:
                self.initial["job_title_choice"] = "other" if self.instance.job_title else ""
            self.initial["job_title_other"] = "" if known else self.instance.job_title

    def clean(self):
        cleaned = super().clean()
        choice = cleaned.get("job_title_choice", "")
        other = (cleaned.get("job_title_other") or "").strip()
        if not self.is_team:
            cleaned["job_title"] = other
        elif choice == "other":
            cleaned["job_title"] = other
            if not other:
                self.add_error("job_title_other", _("Type the job title, or pick one from the list."))
        else:
            cleaned["job_title"] = choice
        error = validate_birthday(cleaned.get("birthday_day"), cleaned.get("birthday_month"))
        if error == "incomplete":
            self.add_error("birthday_day", _("Enter both the day and the month, or leave both empty."))
        elif error == "invalid":
            self.add_error("birthday_day", _("That day does not exist in that month."))
        return cleaned

    def save(self, commit=True):
        membership = super().save(commit=False)
        data = self.cleaned_data
        membership.job_title = data.get("job_title", "")
        membership.birthday_day = data.get("birthday_day")
        membership.birthday_month = data.get("birthday_month")
        if commit:
            membership.save()
        return membership
