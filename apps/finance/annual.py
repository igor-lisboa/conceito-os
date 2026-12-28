"""Annual view: twelve months of Realized and Forecast, and the year's totals (DLV-075; FIN-026; D-68, D-69).

Owner only (FIN-007). The months reuse the cash flow rules, so the opening and closing balances follow the same
carry as the Cash flow tab (FIN-020). One currency per table (D-158): nothing is converted. A month whose opening
is N/D shows N/D for its closing (FIN-022).
"""

from decimal import Decimal

from apps.accounts.permissions import Capability, require_capability
from apps.core.currency import Currency

from .cashflow import month_cash_flow

ZERO = Decimal("0.00")


def year_rows(membership, year, currency=Currency.BRL.value):
    """One row per month in one currency: Realized and Forecast income, expenses, profit and closing (FIN-026)."""
    require_capability(membership, Capability.MANAGE_FINANCE)
    rows = []
    for month in range(1, 13):
        flow = month_cash_flow(membership, year, month, currency=currency)
        rows.append({
            "month": month,
            "realized": flow["rows"]["realized"],
            "forecast": flow["rows"]["forecast"],
        })
    return rows


def year_totals(rows):
    """Yearly income, expenses and profit for both columns, and the December closing (None when N/D)."""
    totals = {}
    for key in ("realized", "forecast"):
        income = sum((row[key]["income"] for row in rows), ZERO)
        expense = sum((row[key]["expense"] for row in rows), ZERO)
        december = rows[-1][key]["closing"]
        totals[key] = {
            "income": income,
            "expense": expense,
            "profit": income - expense,
            "closing": december,
        }
    return totals
