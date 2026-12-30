"""The computed figures of the boosts ledger (BST-004, BST-005, BST-007). Pure functions, no database.

An unknown value is None, shown as N/D. Zero is a value, never N/D.
"""

from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def new_results(before, after):
    """after − before; None (N/D) when either is empty. Negative when after is lower (BST-004)."""
    if before is None or after is None:
        return None
    return after - before


def cost_per_result(spent, new):
    """spent ÷ new results (BST-005).

    None (N/D) when spent or new results is empty, or new results is not above zero.
    """
    if spent is None or new is None or new <= 0:
        return None
    return (Decimal(spent) / Decimal(new)).quantize(CENT, rounding=ROUND_HALF_UP)


def totals(rows):
    """The totals row for the rows the filters show (BST-007, D-130).

    Each amount keeps its own currency, so budget and spent are sums per currency ({code: sum}), never added across
    currencies. Each sum leaves out the rows that lack its value and counts them. The cost per result is per spent
    currency and uses only the rows where both spent and new results are known (PROPOSAL, BST-007).
    `rows` are objects with budget, budget_currency, spent, spent_currency and new_results attributes.
    """
    def column(amount_name, currency_name):
        by_currency = {}
        missing = 0
        for row in rows:
            value = getattr(row, amount_name)
            if value is None:
                missing += 1
                continue
            code = getattr(row, currency_name)
            by_currency[code] = by_currency.get(code, Decimal("0")) + value
        return by_currency, missing

    budget, budget_missing = column("budget", "budget_currency")
    spent, spent_missing = column("spent", "spent_currency")
    known = [row.new_results for row in rows if row.new_results is not None]
    new = sum(known) if known else None  # nothing known is N/D, never 0
    new_missing = sum(1 for row in rows if row.new_results is None)
    cost = {}
    for code in {row.spent_currency for row in rows if row.spent is not None and row.new_results is not None}:
        both = [
            row for row in rows
            if row.spent is not None and row.new_results is not None and row.spent_currency == code
        ]
        cost[code] = cost_per_result(
            sum((row.spent for row in both), Decimal("0")), sum((row.new_results for row in both), 0)
        )
    return {
        "budget": budget,
        "budget_missing": budget_missing,
        "spent": spent,
        "spent_missing": spent_missing,
        "new_results": new,
        "new_results_missing": new_missing,
        "cost_per_result": cost,
    }
