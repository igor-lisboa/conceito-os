from django import forms
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _

from apps.clients.models import Client

from .models import AuditEvent


class ContactForm(forms.Form):
    """A public inquiry. Answers go into a mail draft, never into a database."""

    name = forms.CharField(
        label=_("Your name"), max_length=100,
        widget=forms.TextInput(attrs={"autocomplete": "name"}),
    )
    email = forms.EmailField(
        label=_("Your email"), widget=forms.EmailInput(attrs={"autocomplete": "email"}),
    )
    company = forms.CharField(
        label=_("Company or brand"), max_length=150,
        widget=forms.TextInput(attrs={"autocomplete": "organization"}),
    )
    interest = forms.ChoiceField(
        label=_("How can we help?"), choices=[
            ("", _("Select an option")),
            ("social", _("Social media management")),
            ("content", _("Content planning and production")),
            ("platform", _("MídiaOS for my team")),
            ("other", _("Something else")),
        ],
    )
    message = forms.CharField(
        label=_("Tell us a little about your project"), max_length=2000,
        widget=forms.Textarea(attrs={"rows": 4}),
    )


class AuditFilterForm(forms.Form):
    """Filters for the audit log (AUTH-020). "Who" only offers people who appear in this organization's log,
    and "client" offers the organization's clients. The period is in the organization's time zone."""

    who = forms.ModelChoiceField(label=_("Who"), queryset=None, required=False, empty_label=_("Everyone"))
    # UXC-09: client and the date range are required; the log shows nothing until they are chosen.
    client = forms.ModelChoiceField(label=_("Client"), queryset=None, required=True, empty_label=_("Choose a client"))
    action = forms.CharField(
        label=_("Action starts with"), max_length=80, required=False, help_text=_("For example: content. or client.")
    )
    date_from = forms.DateField(
        label=_("From"), required=True, widget=forms.DateInput(attrs={"type": "date"})
    )
    date_to = forms.DateField(
        label=_("To"), required=True, widget=forms.DateInput(attrs={"type": "date"})
    )

    def __init__(self, *args, organization, **kwargs):
        super().__init__(*args, **kwargs)
        actor_ids = AuditEvent.objects.filter(organization=organization).exclude(actor__isnull=True).values("actor_id")
        self.fields["who"].queryset = get_user_model().objects.filter(id__in=actor_ids).order_by("email")
        self.fields["client"].queryset = Client.objects.filter(organization=organization).order_by("name")

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("date_from"), cleaned.get("date_to")
        if start and end and end < start:
            raise forms.ValidationError(_("The end date cannot be before the start date."))
        return cleaned
