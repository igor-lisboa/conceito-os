"""Phone numbers with a country selector (UXC-02, UXC-35, DLV-217).

The form asks for a country code first, then the number. A number typed with its own "+" keeps that
code and ignores the selector, so any international number is accepted. The stored value is one
string, for example "+55 (11) 91234-5678", and the backend always receives the code with the number.

The selector lists every country (apps/core/countries.py), with its flag and code, and can be searched by typing
(Igor, 2026-12-23). Without JavaScript it is a plain list. A number is accepted when it has 6 to 15 digits.
"""

import re

from django import forms
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _

from .countries import COUNTRIES

DEFAULT_CODE = "55"
MIN_DIGITS = 6
MAX_DIGITS = 15
MAX_LENGTH = 30  # the stored column (Membership.phone and Client.phone)

# (calling code, name) for every country, Brazil first. Shared codes appear once (see countries.py).
COUNTRY_CODES = [(dial, name) for _iso, dial, name in COUNTRIES]
ISO_BY_DIAL = {dial: iso for iso, dial, _name in COUNTRIES}
_ALLOWED_CHARS = re.compile(r"^\+?[0-9 ()./-]+$")


def flag(iso):
    """The flag emoji of a two-letter country code (regional indicator letters)."""
    return "".join(chr(0x1F1E6 + ord(letter) - ord("A")) for letter in iso.upper())


def _choices():
    return [
        (dial, format_lazy("{} {} +{}", flag(iso), name, dial))
        for iso, dial, name in COUNTRIES
    ]


class CountrySelect(forms.Select):
    """The country selector. Each option carries its ISO code and the text the picker searches (name, code)."""

    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex=subindex, attrs=attrs)
        iso = ISO_BY_DIAL.get(str(value), "")
        option["attrs"]["data-iso"] = iso
        option["attrs"]["data-search"] = f"{label} {iso} +{value}".lower()
        # The picker shows the country and its code apart, and only the flag and the code when it is closed.
        option["attrs"]["data-short"] = f"{flag(iso)} +{value}" if iso else f"+{value}"
        option["attrs"]["data-label"] = str(label).removesuffix(f" +{value}")
        option["attrs"]["data-note"] = f"+{value}"
        return option


def split_phone(value):
    """Return (country code, number) for a stored phone string. Unknown codes keep their "+" in the number."""
    value = (value or "").strip()
    if value.startswith("+"):
        for code, _name in sorted(COUNTRY_CODES, key=lambda item: len(item[0]), reverse=True):
            if value[1:].startswith(code):
                return code, value[1 + len(code):].strip()
        return DEFAULT_CODE, value
    return DEFAULT_CODE, value


def compose_phone(code, number):
    """The stored string for a country code and a typed number. An empty number stores nothing."""
    number = " ".join((number or "").split())
    if not number:
        return ""
    if number.startswith("+"):
        return number
    return f"+{code or DEFAULT_CODE} {number}"


def phone_error(value):
    """Return a translated message when a composed phone is not acceptable, else None."""
    if not value:
        return None
    digits = re.sub(r"\D", "", value)
    if not _ALLOWED_CHARS.match(value) or not (MIN_DIGITS <= len(digits) <= MAX_DIGITS):
        return _("Enter a valid phone number, with the country code if it is not Brazil.")
    if len(value) > MAX_LENGTH:
        return _("This phone number is too long.")
    return None


class PhoneWidget(forms.MultiWidget):
    """A country selector followed by the number, joined in one box."""

    template_name = "components/phone_field.html"

    def __init__(self, attrs=None):
        widgets = [
            CountrySelect(
                choices=_choices(),
                attrs={
                    "aria-label": _("Country code"),
                    "data-country-picker": "",
                    "data-picker-sort": "",
                    "data-picker-search": _("Search a country or a code"),
                    "data-country-no-results": _("No country found. Try the name or the code, such as Brazil or +55."),
                },
            ),
            forms.TextInput(
                attrs={
                    # The mask and the example follow the country chosen (D-184); see input-masks.js.
                    "data-mask": "phone",
                    "data-example": _("Ex: %(number)s"),
                    "data-phone-number": "",
                    "inputmode": "tel",
                    "autocomplete": "tel-national",
                    "placeholder": _("Ex: (11) 91234-5678"),
                    "aria-label": _("Phone number"),
                }
            ),
        ]
        super().__init__(widgets, attrs)

    def decompress(self, value):
        code, number = split_phone(value)
        return [code, number]


class PhoneField(forms.MultiValueField):
    """One form field that returns the composed phone string."""

    def __init__(self, **kwargs):
        fields = [
            forms.ChoiceField(choices=_choices(), required=False),
            forms.CharField(required=False, max_length=MAX_LENGTH),
        ]
        kwargs.setdefault("required", False)
        super().__init__(
            fields=fields,
            widget=PhoneWidget(),
            require_all_fields=False,
            **kwargs,
        )

    def compress(self, data_list):
        if not data_list:
            return ""
        code, number = data_list
        return compose_phone(code, number)

    def validate(self, value):
        super().validate(value)
        error = phone_error(value)
        if error:
            raise forms.ValidationError(error, code="invalid")
