from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.utils.translation import gettext_lazy as _

from apps.clients.queries import visible_clients
from apps.core.choices import translated_choices

from .models import Organization, User
from .roles import Role

# Time zones offered in the settings screen. Brazil spans several; UTC is for tests and exports.
TIMEZONE_CHOICES = [
    ("America/Sao_Paulo", "Brasília (São Paulo, Rio, Belo Horizonte)"),
    ("America/Manaus", "Manaus"),
    ("America/Cuiaba", "Cuiabá"),
    ("America/Fortaleza", "Fortaleza, Salvador, Recife"),
    ("America/Belem", "Belém"),
    ("America/Rio_Branco", "Rio Branco"),
    ("America/Noronha", "Fernando de Noronha"),
    ("UTC", "UTC"),
]


class EmailAuthenticationForm(AuthenticationForm):
    """Login form that asks for an email address. Usernames do not sign in (TD-S5)."""

    username = forms.CharField(label=_("Email"), widget=forms.TextInput(attrs={"autofocus": True}))


class InviteMemberForm(forms.Form):
    email = forms.EmailField(label=_("Email"), max_length=254)
    role = forms.ChoiceField(label=_("Role"), choices=translated_choices(Role))
    clients = forms.ModelMultipleChoiceField(
        label=_("Clients this person can see"),
        queryset=None,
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
    """The person's own name and email. Changing the email (the sign-in address) needs the current password."""

    current_password = forms.CharField(
        label=_("Current password"),
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
        required=False,
        help_text=_("Only needed to change your email."),
    )

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email"]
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
    timezone = forms.ChoiceField(label=_("Time zone"), choices=TIMEZONE_CHOICES, initial="America/Sao_Paulo")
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
    timezone = forms.ChoiceField(label=_("Time zone"), choices=TIMEZONE_CHOICES)

    class Meta:
        model = Organization
        fields = ["name", "timezone", "task_reminder_days"]
        labels = {
            "name": _("Organization name"),
            "task_reminder_days": _("Remind about tasks this many days before they are due"),
        }
