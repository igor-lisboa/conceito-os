"""What a page is filtered by, in words (NAV-014, D-173): every page says which filters are in use."""

import datetime as dt
from urllib.parse import urlencode

from django import template
from django.utils.formats import date_format

register = template.Library()


def _query_without(params, *names):
    """The page's query string without these parameters. A page number goes too: the list it counted has changed."""
    kept = params.copy()
    for name in list(kept):
        if name in names or name == "page" or name.endswith("_page"):
            del kept[name]
    return "?" + kept.urlencode()


@register.simple_tag
def label(field):
    """The label of a form field without Django's trailing colon, so every form reads the same."""
    return field.label_tag(label_suffix="")


@register.simple_tag(takes_context=True)
def shared_query(context, *names):
    """"?client=..." with the filters of this page that another page also knows, or an empty string."""
    params = context["request"].GET
    kept = {name: params[name] for name in names if params.get(name)}
    return "?" + urlencode(kept) if kept else ""


@register.simple_tag(takes_context=True)
def filters_in_use(context, form, without=""):
    """[{label, value, remove_url}] of the filters set on a filter form. An empty or wrong value is left out.
    `without` names a filter the page already shows by itself. `remove_url` is the page without that one filter."""
    if not form.is_bound:
        return []
    form.is_valid()  # fills cleaned_data
    request = context["request"]
    focused = bool(getattr(getattr(request, "focus", None), "chosen", None))
    return [
        {
            "label": form[name].label,
            "value": _in_words(name, field, form.cleaned_data[name]),
            # In focus mode the client stays: leaving focus mode is what removes it (NAV-026).
            "remove_url": "" if focused and name == "client" else _query_without(request.GET, form.add_prefix(name)),
        }
        for name, field in form.fields.items()
        if name != without and form.cleaned_data.get(name) and not form[name].is_hidden
    ]


def _in_words(name, field, value):
    if isinstance(value, dt.date):
        return date_format(value, "YEAR_MONTH_FORMAT" if name == "month" else "SHORT_DATE_FORMAT")
    if isinstance(value, str) and hasattr(field, "choices"):
        return dict(field.choices).get(value, value)
    return value
