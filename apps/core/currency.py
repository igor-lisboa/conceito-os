"""Currencies for money amounts (D-130, UXC-57): each amount keeps its own currency.

There is no conversion and no exchange rate. Totals are shown per currency and never added across currencies.
The list is a Claude's call (PROPOSAL): the common currencies of the markets the agency works in; Igor can add more.
"""

from decimal import ROUND_HALF_UP, Decimal

from .choices import translated_choices
from .enums import LabeledEnum

CENT = Decimal("0.01")


class Currency(LabeledEnum):
    BRL = ("BRL", "Brazilian real")
    USD = ("USD", "US dollar")
    EUR = ("EUR", "Euro")
    GBP = ("GBP", "Pound sterling")
    ARS = ("ARS", "Argentine peso")
    CLP = ("CLP", "Chilean peso")
    COP = ("COP", "Colombian peso")
    MXN = ("MXN", "Mexican peso")


SYMBOLS = {
    "BRL": "R$", "USD": "US$", "EUR": "€", "GBP": "£",
    "ARS": "AR$", "CLP": "CLP$", "COP": "COP$", "MXN": "MX$",
}


def company_currencies(organization, current=None):
    """The company's currencies as (code, label), plus the one an old amount already has, so it still shows."""
    labels = dict(translated_choices(Currency))
    codes = list(organization.currencies or [Currency.BRL.value])
    if current is not None and current not in codes:
        codes.append(current)
    return [(code, labels[code]) for code in codes if code in labels]


def format_money(amount, code=Currency.BRL.value):
    """'R$ 1.234,56' style text for an amount in its own currency (pt-BR separators, symbol first)."""
    amount = Decimal(amount or 0).quantize(CENT, rounding=ROUND_HALF_UP)
    text = f"{abs(amount):,.2f}".replace(",", "#").replace(".", ",").replace("#", ".")
    sign = "-" if amount < 0 else ""
    return f"{sign}{SYMBOLS.get(code, code)} {text}"
