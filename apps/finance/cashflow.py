"""Cash flow: opening balances, the month's Realized and Forecast figures, and totals by category (DLV-074;
FIN-020 to FIN-023, FIN-025; D-69, D-71, D-158, G-19).

Owner only (FIN-007): every rule checks MANAGE_FINANCE first.

Every figure is for one currency (D-130, D-158): an opening balance, its carry and the categories never mix
currencies, and nothing is converted. The default is reais.

- The opening balance of a month is the one typed for it in that currency, or, when none is typed, the closing of
  the earlier month in that currency. The carry uses **realized** figures only (paid entries), so pending money never
  moves the balance (D-69, G-19). The nearest typed month before the requested one is the starting point; with none,
  the answer is N/D (FIN-022).
- The Forecast closing is the same opening plus the forecast profit (paid plus pending).
- Every typed opening balance, and every change to one, is audited with its old and new amount (FIN-021).
"""

from collections import defaultdict
from decimal import Decimal

from django.db import transaction
from django.db.models import Q, Sum

from apps.accounts.permissions import Capability, require_capability
from apps.core.audit import record_event
from apps.core.currency import Currency, company_currencies
from apps.core.exceptions import DomainError

from .entries import month_bounds, month_totals
from .models import CategoryType, EntryStatus, FinanceEntry, MonthOpeningBalance

OPENING_BALANCE_SET = "finance.opening_balance_set"
ZERO = Decimal("0.00")


def _check_currency(currency):
    if currency not in {code.value for code in Currency}:
        raise DomainError("Unknown currency.")


def currencies_in_use(membership):
    """The company's currencies in its own order, then any other one that already has money in it (D-158, D-195).

    A currency the company chose shows before its first entry, so its opening balance can be typed. One the company
    no longer uses stays while it has an entry or an opening balance, so no amount disappears.
    """
    chosen = [code for code, _label in company_currencies(membership.organization)]
    codes = set(
        FinanceEntry.objects.filter(organization=membership.organization).values_list("currency", flat=True)
    )
    codes |= set(
        MonthOpeningBalance.objects.filter(organization=membership.organization).values_list("currency", flat=True)
    )
    return [*chosen, *sorted(codes - set(chosen))]


def _shift(year, month, delta):
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


def realized_profit(membership, year, month, currency=Currency.BRL.value):
    """Income minus expenses of the paid entries due in the month, in one currency (the carry uses this, FIN-020)."""
    first, last = month_bounds(year, month)
    totals = month_totals(membership, first, last, currency=currency)["realized"]
    return totals[CategoryType.INCOME.value] - totals[CategoryType.EXPENSE.value]


def opening_balance(membership, year, month, currency=Currency.BRL.value):
    """The opening balance of a month in one currency, and where it came from: ("typed" | "carried", amount),
    or (None, None) = N/D.

    FIN-020 to FIN-022. The carry walks forward from the nearest typed month of the same currency, adding each
    month's realized profit in that currency.
    """
    require_capability(membership, Capability.MANAGE_FINANCE)
    typed = (
        MonthOpeningBalance.objects.filter(organization=membership.organization, currency=currency)
        .filter(Q(year__lt=year) | Q(year=year, month__lte=month))
        .order_by("-year", "-month")
        .first()
    )
    if typed is None:
        return None, None
    if (typed.year, typed.month) == (year, month):
        return "typed", typed.amount
    amount = typed.amount
    cursor = (typed.year, typed.month)
    while cursor != (year, month):
        amount += realized_profit(membership, *cursor, currency=currency)
        cursor = _shift(*cursor, 1)
    return "carried", amount


def month_cash_flow(membership, year, month, currency=Currency.BRL.value):
    """Realized and Forecast for one month in one currency: opening, income, expenses, profit and closing (FIN-025).

    Each figure is None when the opening balance is N/D, so the page can show N/D instead of a number (FIN-022).
    """
    first, last = month_bounds(year, month)
    totals = month_totals(membership, first, last, currency=currency)
    source, opening = opening_balance(membership, year, month, currency=currency)
    rows = {}
    for label, key in (("realized", "realized"), ("forecast", "forecast")):
        income = totals[key][CategoryType.INCOME.value]
        expense = totals[key][CategoryType.EXPENSE.value]
        profit = income - expense
        rows[label] = {
            "income": income,
            "expense": expense,
            "profit": profit,
            "opening": opening,
            "closing": None if opening is None else opening + profit,
        }
    return {"opening_source": source, "opening": opening, "rows": rows}


def category_totals(membership, year, month, currency=Currency.BRL.value):
    """Income and expenses by category for the month in one currency, Realized and Forecast (FIN-025)."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    first, last = month_bounds(year, month)
    grouped = (
        FinanceEntry.objects.filter(
            organization=membership.organization, due_date__range=(first, last), currency=currency,
        )
        .values("type", "category__name", "status")
        .annotate(total=Sum("amount"))
        .order_by("type", "category__name")
    )
    by_key = defaultdict(lambda: {"realized": ZERO, "forecast": ZERO})
    for row in grouped:
        key = (row["type"], row["category__name"])
        by_key[key]["forecast"] += row["total"]
        if row["status"] == EntryStatus.PAID.value:
            by_key[key]["realized"] += row["total"]
    return [
        {"type": category_type, "name": name, **figures}
        for (category_type, name), figures in sorted(by_key.items())
    ]


@transaction.atomic
def set_opening_balance(membership, year, month, amount, currency=Currency.BRL.value):
    """Type or correct the opening balance of a month in one currency (FIN-020, FIN-021).

    `amount` may be negative or zero.
    """
    require_capability(membership, Capability.MANAGE_FINANCE)
    if amount is None:
        raise DomainError("Enter the opening balance.")
    if not 1 <= month <= 12:
        raise DomainError("Choose a month.")
    _check_currency(currency)
    row, created = MonthOpeningBalance.objects.get_or_create(
        organization=membership.organization,
        year=year,
        month=month,
        currency=currency,
        defaults={"amount": amount},
    )
    previous = None if created else row.amount
    if not created:
        row.amount = amount
        row.save(update_fields=["amount", "updated_at"])
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=OPENING_BALANCE_SET,
        entity=row,
        metadata={
            "month": f"{year:04d}-{month:02d}",
            "currency": currency,
            "from": None if previous is None else str(previous),
            "to": str(amount),
        },
    )
    return row
