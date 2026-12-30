"""Conceito DNA: the brand's memory, read from the records that exist (AI-010, AI-011, BRD-009; D-208).

Nothing is generated here. Every line says which record it comes from. A piece that does not exist is None, and the
page shows N/D.
"""

from apps.accounts.permissions import Capability
from apps.clients.models import Campaign
from apps.clients.services import brand_xray_of
from apps.production.models import Approval

from .access import require_client
from .documents import IDENTITY, STRATEGY
from .models import IdentityVersion, StrategyVersion, VersionState
from .versions import approved

FEEDBACK_SHOWN = 10


def dna_of(membership, client):
    """Any team member of the client reads it, freelancers too: only approved material is here (role matrix)."""
    require_client(membership, client, Capability.ACCESS_INTERNAL)
    strategy, identity = approved(client, STRATEGY), approved(client, IDENTITY)
    direction = None
    if identity and identity.chosen_direction is not None:
        direction = identity.content["directions"][identity.chosen_direction]
    xray = brand_xray_of(client)
    decisions = [
        *StrategyVersion.objects.filter(client=client, state__in=[VersionState.APPROVED, VersionState.RETURNED]),
        *IdentityVersion.objects.filter(client=client, state__in=[VersionState.APPROVED, VersionState.RETURNED]),
    ]
    return {
        "tone": xray.tone_of_voice if xray else "",
        "strategy": strategy,
        "identity": identity,
        "direction": direction,
        "decisions": sorted(decisions, key=lambda version: version.answered_at, reverse=True),
        "campaigns": Campaign.objects.filter(client=client).order_by("-starts_on", "name")[:FEEDBACK_SHOWN],
        "feedback": Approval.objects.filter(
            content__client=client, content__deleted_at__isnull=True, stage="client", decision="changes_requested",
        ).exclude(comment="").select_related("content").order_by("-created_at")[:FEEDBACK_SHOWN],
    }
