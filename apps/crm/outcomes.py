"""Leads that signed a contract or declined, grouped by the month they got that outcome (CRM outcomes).

The month is the day of the lead's last move into its current stage. A lead created directly in that stage
has no such move, so its creation date is used (Claude's call, 2026-12-28). A month's
leads load only when someone opens that month, inside the board's own column (D-165).
"""

import datetime

from django.db.models import F, OuterRef, Subquery
from django.db.models.functions import Coalesce, TruncMonth

from .models import Lead, LeadMove, LeadStage

OUTCOME_STAGES = (LeadStage.CLOSED.value, LeadStage.DECLINED.value)


def _outcomes(organization, stage):
    last_move = (
        LeadMove.objects.filter(lead=OuterRef("pk"), to_stage=OuterRef("stage"))
        .order_by("-moved_at")
        .values("moved_at")[:1]
    )
    return Lead.objects.filter(organization=organization, stage=stage).annotate(
        outcome_at=Coalesce(Subquery(last_move), F("created_at"))
    )


def outcome_months(organization, stage):
    """The months in which leads reached this outcome, newest first. No counts: the board shows none (D-165)."""
    return list(
        _outcomes(organization, stage)
        .annotate(month=TruncMonth("outcome_at"))
        .order_by("-month")
        .values_list("month", flat=True)
        .distinct()
    )


def month_leads(organization, stage, year, month):
    """The leads that reached this outcome in this month, newest first."""
    leads = _outcomes(organization, stage).select_related("owner__user")
    return leads.filter(outcome_at__year=year, outcome_at__month=month).order_by(
        "-outcome_at", "-id"
    )


def parse_month(text):
    """'2026-12' to (2026, 12); anything else is None, so the page answers not found."""
    try:
        parsed = datetime.datetime.strptime(text, "%Y-%m")
    except (TypeError, ValueError):
        return None
    return parsed.year, parsed.month
