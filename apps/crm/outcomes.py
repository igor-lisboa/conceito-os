"""Leads that signed a contract or declined, grouped by the month they got that outcome (CRM outcomes).

The month is the day of the lead's last move into its current stage. A lead created directly in that stage
has no such move, so its creation date is used (Claude's call, 2026-12-28). Counts come from the database;
a month's leads load only when someone opens that month.
"""

import datetime

from django.db.models import Count, F, OuterRef, Subquery
from django.db.models.functions import Coalesce, TruncMonth

from .models import Lead, LeadMove, LeadStage

OUTCOME_STAGES = (LeadStage.CLOSED.value, LeadStage.DECLINED.value)


def _outcomes(organization):
    last_move = (
        LeadMove.objects.filter(lead=OuterRef("pk"), to_stage=OuterRef("stage"))
        .order_by("-moved_at")
        .values("moved_at")[:1]
    )
    return Lead.objects.filter(organization=organization, stage__in=OUTCOME_STAGES).annotate(
        outcome_at=Coalesce(Subquery(last_move), F("created_at"))
    )


def month_groups(organization):
    """One row per month: the first day of the month and the counts of signed and declined leads."""
    rows = (
        _outcomes(organization)
        .annotate(month=TruncMonth("outcome_at"))
        .values("month", "stage")
        .annotate(total=Count("id"))
        .order_by("-month")
    )
    groups = {}
    for row in rows:
        group = groups.setdefault(row["month"], {"month": row["month"], "signed": 0, "declined": 0})
        key = "signed" if row["stage"] == LeadStage.CLOSED.value else "declined"
        group[key] += row["total"]
    return list(groups.values())


def month_leads(organization, year, month):
    """The leads that got an outcome in this month, newest first, for one month's list."""
    return _outcomes(organization).filter(outcome_at__year=year, outcome_at__month=month).order_by(
        "-outcome_at", "-id"
    )


def parse_month(text):
    """'2026-12' to (2026, 12); anything else is None, so the page answers not found."""
    try:
        parsed = datetime.datetime.strptime(text, "%Y-%m")
    except (TypeError, ValueError):
        return None
    return parsed.year, parsed.month
