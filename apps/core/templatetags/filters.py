"""What a page is filtered by, in words (NAV-014, D-173): every page says which filters are in use."""

import datetime as dt

from django import template
from django.utils.formats import date_format

register = template.Library()


@register.simple_tag
def filters_in_use(form, without=""):
    """[{label, value}] of the filters set on a filter form. An empty or wrong value is left out.
    `without` names a filter the page already shows by itself."""
    if not form.is_bound:
        return []
    form.is_valid()  # fills cleaned_data
    return [
        {"label": form[name].label, "value": _in_words(name, field, form.cleaned_data[name])}
        for name, field in form.fields.items()
        if name != without and form.cleaned_data.get(name) and not form[name].is_hidden
    ]


def _in_words(name, field, value):
    if isinstance(value, dt.date):
        return date_format(value, "YEAR_MONTH_FORMAT" if name == "month" else "SHORT_DATE_FORMAT")
    if isinstance(value, str) and hasattr(field, "choices"):
        return dict(field.choices).get(value, value)
    return value
