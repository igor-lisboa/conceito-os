"""The boost form (BST-002, BST-003). Money is typed in pt-BR and parsed with the finance rules (FIN-027)."""

from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from apps.core.choices import translated_choices
from apps.core.currency import Currency
from apps.core.date_inputs import DayInput
from apps.core.exceptions import DomainError
from apps.finance.money import parse_amount

from .models import BoostMetric, BoostPhase, BoostResult, BoostStatus


def _optional_choices(enum_cls):
    return [("", "—")] + translated_choices(enum_cls)


class BoostFilterForm(forms.Form):
    """The filters of the boosts list. The month travels hidden, so filtering keeps it (NAV-014)."""

    month = forms.CharField(required=False, widget=forms.HiddenInput())
    client = forms.ModelChoiceField(label=_("Client"), queryset=None, required=False, empty_label=_("All clients"))

    def __init__(self, *args, clients, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["client"].queryset = clients


class BoostForm(forms.Form):
    date = forms.DateField(label=_("Date"), widget=DayInput())
    client_pk = forms.ChoiceField(label=_("Client"))
    theme = forms.CharField(required=False, max_length=200, label=_("Theme"))
    content_link = forms.URLField(required=False, max_length=500, label=_("Content link"))
    audience = forms.CharField(required=False, max_length=200, label=_("Audience"))
    metric = forms.ChoiceField(label=_("Metric"), choices=translated_choices(BoostMetric))
    budget = forms.CharField(required=False, max_length=20, label=_("Budget"),
                             widget=forms.TextInput(attrs={"inputmode": "decimal", "placeholder": _("Ex: 1.500,00")}))
    budget_currency = forms.ChoiceField(
        label=_("Budget currency"), required=False, choices=translated_choices(Currency), initial=Currency.BRL.value
    )
    duration_days = forms.IntegerField(required=False, min_value=0, label=_("Duration (days)"))
    before = forms.IntegerField(required=False, min_value=0, label=_("Before"))
    after = forms.IntegerField(required=False, min_value=0, label=_("After"))
    spent = forms.CharField(required=False, max_length=20, label=_("Total spent"),
                            widget=forms.TextInput(attrs={"inputmode": "decimal", "placeholder": _("Ex: 300,00")}))
    spent_currency = forms.ChoiceField(label=_("Spent currency"), required=False, choices=translated_choices(Currency),
                                       initial=Currency.BRL.value)
    status = forms.ChoiceField(
        label=_("Status"), choices=translated_choices(BoostStatus), initial=BoostStatus.ANALYSIS.value
    )
    phase = forms.ChoiceField(label=_("Phase"), required=False, choices=_optional_choices(BoostPhase))
    result = forms.ChoiceField(label=_("Result"), required=False, choices=_optional_choices(BoostResult))

    def __init__(self, *args, client_choices=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["client_pk"].choices = [("", "—")] + [(str(c.pk), c.name) for c in client_choices]

    def _money(self, name):
        raw = (self.cleaned_data.get(name) or "").strip()
        if not raw:
            return None
        try:
            return parse_amount(raw, allow_zero=True)
        except DomainError:
            raise ValidationError(_("Enter an amount such as 1.500,00.")) from None

    def clean_budget(self):
        return self._money("budget")

    def clean_spent(self):
        return self._money("spent")

    def clean_client_pk(self):
        value = self.cleaned_data.get("client_pk")
        if not value:
            raise ValidationError(_("Choose the client."))
        return value
