"""Money in reais: typed in pt-BR, shown in pt-BR, stored as an exact decimal (FIN-027, DAT-009).

Never a float. The typed forms accepted are "1234,56", "1.234,56", "1234" and "1.234" (a dot followed by three
digits is a thousands separator). A dot alone with two digits is refused, so 12.5 is not read as 125.
"""

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from apps.core.exceptions import DomainError

MAX_AMOUNT = Decimal("9999999999.99")  # fits DecimalField(max_digits=12, decimal_places=2)
CENT = Decimal("0.01")

_GROUPED = re.compile(r"\d{1,3}(\.\d{3})+")
_DIGITS = re.compile(r"\d+")


def parse_amount(text, allow_zero=False):
    """Return the amount as a Decimal with two places. Raises DomainError with a message identifier."""
    value = (text or "").strip().replace("R$", "").replace(" ", "").replace("\u00a0", "")
    if not value:
        raise DomainError("Enter the amount.")
    if "," in value:
        whole, _sep, cents = value.rpartition(",")
        if not cents.isdigit() or len(cents) > 2:
            raise DomainError("Enter an amount like 1.234,56.")
        if not (_DIGITS.fullmatch(whole) or _GROUPED.fullmatch(whole)):
            raise DomainError("Enter an amount like 1.234,56.")
        digits = whole.replace(".", "")
        value = f"{digits}.{cents.ljust(2, '0')}"
    elif _GROUPED.fullmatch(value):
        value = value.replace(".", "")
    elif not _DIGITS.fullmatch(value):
        raise DomainError("Enter an amount like 1.234,56.")
    try:
        amount = Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)
    except InvalidOperation:
        raise DomainError("Enter an amount like 1.234,56.") from None
    if amount < 0 or (amount == 0 and not allow_zero):
        raise DomainError("The amount must be above zero.")
    if amount > MAX_AMOUNT:
        raise DomainError("The amount is too large.")
    return amount


def parse_balance(text):
    """An opening balance: like parse_amount, but zero and a leading minus sign (a negative balance) are allowed."""
    value = (text or "").strip()
    negative = value.startswith("-")
    if negative:
        value = value[1:].strip()
    amount = parse_amount(value, allow_zero=True)
    return -amount if negative else amount


def format_brl(amount):
    """R$ 1.234,56 for a Decimal (FIN-027)."""
    amount = Decimal(amount or 0).quantize(CENT, rounding=ROUND_HALF_UP)
    negative = amount < 0
    text = f"{abs(amount):,.2f}"  # 1,234.56
    text = text.replace(",", "#").replace(".", ",").replace("#", ".")
    return f"{'-' if negative else ''}R$ {text}"
