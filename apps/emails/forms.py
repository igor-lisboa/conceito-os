from django import forms
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import Organization

from .models import EmailStatus


class EmailFilterForm(forms.Form):
    search = forms.CharField(label=_("Recipient or subject"), required=False, max_length=200)
    company = forms.ModelChoiceField(
        label=_("Company"), required=False, empty_label=_("All"), queryset=Organization.objects.order_by("name"))
    status = forms.ChoiceField(label=_("Status"), required=False, choices=[("", _("All")), *EmailStatus.choices])
    opened = forms.ChoiceField(
        label=_("Opened"), required=False, choices=[("", _("All")), ("yes", _("Yes")), ("no", _("No"))])
