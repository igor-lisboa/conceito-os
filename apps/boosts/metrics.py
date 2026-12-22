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
    """The totals row for the rows the filters show (BST-007).

    Each sum leaves out the rows that lack its value and counts them. The total cost per result uses only the rows
    where both spent and new results are known (PROPOSAL, BST-007).
    `rows` are objects with budget, spent and new_results attributes.
    """
    def column(name):
        values = [getattr(row, name) for row in rows]
        known = [value for value in values if value is not None]
        return sum(known, Decimal("0")), len(values) - len(known)

    budget, budget_missing = column("budget")
    spent, spent_missing = column("spent")
    new, new_missing = column("new_results")
    both = [row for row in rows if row.spent is not None and row.new_results is not None]
    both_spent = sum((row.spent for row in both), Decimal("0"))
    both_new = sum((row.new_results for row in both), 0)
    return {
        "budget": budget,
        "budget_missing": budget_missing,
        "spent": spent,
        "spent_missing": spent_missing,
        "new_results": new,
        "new_results_missing": new_missing,
        "cost_per_result": cost_per_result(both_spent, both_new),
    }
