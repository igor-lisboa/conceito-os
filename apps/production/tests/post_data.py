"""Shared test values for the rules of a new post (PRO-015, PRO-046, PRO-049)."""

import datetime as dt

from apps.core.actors import actor_for
from apps.production.composition import build_content_service
from apps.production.domain.states import ContentState

PLANNED_FOR = dt.datetime(2026, 12, 20, 12, 0, tzinfo=dt.UTC)


def send_to_client(owner, content_id):
    """Take a new post through the team's stages, so the client can read it (POR-029)."""
    service, actor = build_content_service(), actor_for(owner)
    for state in (ContentState.PLANNED, ContentState.IN_PRODUCTION, ContentState.INTERNAL_REVIEW):
        service.move_to(actor, content_id, state)
    service.decide_internal(actor, content_id, approve=True, comment="")
