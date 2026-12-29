from django import forms
from django.utils.dates import MONTHS
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from apps.core.choices import translated_choices
from apps.core.currency import Currency
from apps.core.exceptions import DomainError

from .models import CategoryType, EntryStatus, FinanceCategory, RecurringFrequency
from .money import parse_amount

WEEKDAY_CHOICES = [
    ("0", _("Monday")), ("1", _("Tuesday")), ("2", _("Wednesday")), ("3", _("Thursday")),
    ("4", _("Friday")), ("5", _("Saturday")), ("6", _("Sunday")),
]


MONTH_CHOICES = [("", _("The due date's month")), *MONTHS.items()]


class CategorySelect(forms.Select):
    """Each option says its type, so form-conditions.js offers only the categories of the chosen type (FIN-019)."""

    def create_option(self, name, value, *args, **kwargs):
        option = super().create_option(name, value, *args, **kwargs)
        category = getattr(value, "instance", None)
        if category is not None:
            option["attrs"]["data-option-for"] = category.type
        return option


class EntryForm(forms.Form):
    """The entry form. The amount is typed in pt-BR and parsed here; the rules are in entries.py."""

    description = forms.CharField(label=_("Description"), max_length=200)
    entry_type = forms.ChoiceField(label=_("Type"), choices=translated_choices(CategoryType))
    category = forms.ModelChoiceField(
        label=_("Category"), queryset=FinanceCategory.objects.none(), empty_label=_("Choose a category"),
        widget=CategorySelect(attrs={"data-options-follow": "entry_type"}),
    )
    amount = forms.CharField(label=_("Amount"), help_text=_("For example 1.234,56"))
    # Empty means reais (the default, D-130), so a form posted without the field still saves.
    currency = forms.ChoiceField(
        label=_("Currency"), required=False, choices=translated_choices(Currency), initial=Currency.BRL.value,
    )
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
    repeat_month = forms.TypedChoiceField(
        label=_("Month"), required=False, choices=MONTH_CHOICES, coerce=int, empty_value=None,
        help_text=_("The first entry is the first such day from the due date on."),
    )
    repeat_on = forms.ChoiceField(
        label=_("Repeats on"), required=False, initial="day_of_month", widget=forms.RadioSelect,
        choices=[("day_of_month", _("A day of the month")), ("business_day", _("A business day of the month"))],
    )
    repeat_business_day = forms.IntegerField(
        label=_("Business day of the month"), required=False, min_value=1, max_value=23,
        help_text=_("For example 5 is the fifth business day"),
    )
    repeat_weekday = forms.ChoiceField(
        label=_("Day of the week"), required=False, choices=WEEKDAY_CHOICES,
    )
    scope = forms.ChoiceField(
        label=_("Apply the change to"), required=False, initial="one",
        choices=[("one", _("This entry only")), ("future", _("This entry and the future pending ones"))],
    )

    def __init__(self, *args, categories, clients, creating=True, repeating=False, currencies=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = categories
        self.fields["client"].queryset = clients
        if currencies:
            # The company's currencies (Igor, 2026-12-28): a new entry starts in the first one.
            self.fields["currency"].choices = currencies
            if creating:
                self.fields["currency"].initial = currencies[0][0]
        if not creating:
            for name in ("repeats", "repeat_day", "frequency", "repeat_month", "repeat_on", "repeat_business_day",
                         "repeat_weekday"):
                del self.fields[name]
        if not (not creating and repeating):
            del self.fields["scope"]

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("repeats"):
            frequency = cleaned.get("frequency")
            if not frequency:
                self.add_error("frequency", gettext("Choose how often it repeats."))
            if frequency == RecurringFrequency.WEEKLY.value and cleaned.get("repeat_weekday") in (None, ""):
                self.add_error("repeat_weekday", gettext("Choose a day of the week."))
            weekly = frequency == RecurringFrequency.WEEKLY.value
            on_business_day = not weekly and cleaned.get("repeat_on") == "business_day"
            if on_business_day and cleaned.get("repeat_business_day") is None and (
                "repeat_business_day" not in self.errors
            ):
                self.add_error("repeat_business_day", gettext("Enter the business day of the month."))
            if cleaned.get("status") == EntryStatus.PAID.value:
                self.add_error("status", gettext("A repeating entry starts pending."))
            # D-166: only the day field of the chosen rule counts; anything typed in another one is dropped.
            used = "repeat_day"
            if weekly:
                used = "repeat_weekday"
            elif on_business_day:
                used = "repeat_business_day"
            for name in ("repeat_day", "repeat_business_day", "repeat_weekday"):
                if name != used:
                    cleaned[name] = None
        return cleaned

    def clean_amount(self):
        try:
            return parse_amount(self.cleaned_data["amount"])
        except DomainError as error:
            raise forms.ValidationError(gettext(error.message)) from None
