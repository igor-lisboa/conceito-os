"""Reading amounts typed by people (DLV-010 input masks).

The money mask shows amounts as R$ 1.234,56 (screens.md). Pasted or typed
values may also use the English form 1,234.56, so both are accepted: the last
separator followed by one or two digits is the decimal point, and any other
separator only groups thousands.
"""

import re
from decimal import Decimal

_AMOUNT = re.compile(r"^\d+(?:[.,]\d{3})*(?:[.,]\d{1,2})?$")
_DECIMAL_PART = re.compile(r"[.,](\d{1,2})$")


def parse_money(text):
    """Return the amount as a Decimal with two places. Raises ValueError when the text is not an amount."""
    cleaned = text.strip().replace("R$", "").replace(" ", "")
    if not _AMOUNT.match(cleaned):
        raise ValueError(f"not an amount: {text!r}")
    decimals = "00"
    whole = cleaned
    match = _DECIMAL_PART.search(cleaned)
    if match:
        decimals = match.group(1).ljust(2, "0")
        whole = cleaned[: match.start()]
    digits = re.sub(r"[.,]", "", whole)
    return Decimal(f"{digits}.{decimals}")
