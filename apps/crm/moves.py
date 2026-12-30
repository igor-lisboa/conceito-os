"""Moving a lead between the board's columns (CRM-015, CRM-016, CRM-017; D-74, D-16).

The rule lives here, not in the page: the permission is checked on every move, an anonymized lead cannot move,
and every real move is logged with who, when, from and to. A move to the same column is not a move.
A lead goes to Declined only with the reason (CRM-010).
"""

from django.db import transaction

from apps.accounts.permissions import Capability, require_capability
from apps.core.exceptions import DomainError, NotFound

from .models import LeadMove, LeadStage


@transaction.atomic
def move_lead(membership, lead, to_stage, reason=""):
    require_capability(membership, Capability.MANAGE_CRM)
    if lead.organization_id != membership.organization_id:
        raise NotFound("Lead not found.")
    if lead.is_anonymized:
        raise DomainError("An anonymized lead cannot be moved.")
    if to_stage not in LeadStage.values():
        raise DomainError("Unknown stage.")
    if to_stage == lead.stage:
        return lead

    if to_stage == LeadStage.DECLINED.value:
        reason = (reason or "").strip()
        if not reason:
            raise DomainError("Write why the lead declined.")
        if len(reason) > 300:
            raise DomainError("The text is too long.")
        lead.decline_reason = reason

    previous = lead.stage
    lead.stage = to_stage
    lead.save(update_fields=["stage", "decline_reason", "updated_at"])
    LeadMove.objects.create(
        organization_id=lead.organization_id,
        lead=lead,
        from_stage=previous,
        to_stage=to_stage,
        moved_by=membership.user,
    )
    return lead
