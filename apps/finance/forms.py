from django import forms
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from apps.core.choices import translated_choices
from apps.core.exceptions import DomainError

from .models import CategoryType, EntryStatus, FinanceCategory, RecurringFrequency
from .money import parse_amount


class EntryForm(forms.Form):
    """The entry form. The amount is typed in pt-BR and parsed here; the rules are in entries.py."""

    description = forms.CharField(label=_("Description"), max_length=200)
    entry_type = forms.ChoiceField(label=_("Type"), choices=translated_choices(CategoryType))
    category = forms.ModelChoiceField(label=_("Category"), queryset=FinanceCategory.objects.none())
    amount = forms.CharField(label=_("Amount (R$)"), help_text=_("For example 1.234,56"))
    due_date = forms.DateField(label=_("Due date"), widget=forms.DateInput(attrs={"type": "date"}))
    client = forms.ModelChoiceField(label=_("Client"), queryset=None, required=False, empty_label=_("No client"))
    status = forms.ChoiceField(label=_("Status"), choices=translated_choices(EntryStatus))
    paid_on = forms.DateField(
        label=_("Paid on"), required=False, widget=forms.DateInput(attrs={"type": "date"}),
        help_text=_("Leave empty to use today"),
    )
    notes = forms.CharField(label=_("Notes"), required=False, max_length=1000, widget=forms.Textarea(attrs={"rows": 3}))

    repeats = forms.BooleanField(label=_("Repeats?"), required=False)
    repeat_day = forms.IntegerField(
        label=_("Day of the month"), required=False, min_value=1, max_value=31,
        help_text=_("Leave empty to use the due date's day"),
    )
    frequency = forms.ChoiceField(
        label=_("Frequency"), required=False, choices=translated_choices(RecurringFrequency),
    )
    scope = forms.ChoiceField(
        label=_("Apply the change to"), required=False, initial="one",
        choices=[("one", _("This entry only")), ("future", _("This entry and the future pending ones"))],
    )

    def __init__(self, *args, categories, clients, creating=True, repeating=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = categories
        self.fields["client"].queryset = clients
        if not creating:
            del self.fields["repeats"], self.fields["repeat_day"], self.fields["frequency"]
        if not (not creating and repeating):
            del self.fields["scope"]

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("repeats"):
            if not cleaned.get("frequency"):
                self.add_error("frequency", gettext("Choose how often it repeats."))
            if cleaned.get("status") == EntryStatus.PAID.value:
                self.add_error("status", gettext("A repeating entry starts pending."))
        return cleaned

    def clean_amount(self):
        try:
            return parse_amount(self.cleaned_data["amount"])
        except DomainError as error:
            raise forms.ValidationError(gettext(error.message)) from None
