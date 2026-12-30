"""What the team found about a client: facts, hypotheses and competitors (STR-001, STR-002, STR-006, STR-007)."""

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator

from apps.core.exceptions import DomainError, NotFound
from apps.core.timezones import company_today

from .access import audit, require_client
from .models import ClaimKind, Competitor, ResearchClaim, Topic


def clean_link(url):
    url = (url or "").strip()
    if url:
        try:
            URLValidator(schemes=["http", "https"])(url)
        except ValidationError:
            raise DomainError("Enter a valid link, starting with https://.") from None
        if len(url) > 500:
            raise DomainError("The text is too long.")
    return url


def add_competitor(membership, client, *, name, url=""):
    require_client(membership, client)
    name = (name or "").strip()
    if not name or len(name) > 120:
        raise DomainError("Enter the name of the competitor, up to 120 characters.")
    competitor = Competitor.objects.create(
        organization=client.organization, client=client, name=name, url=clean_link(url), created_by=membership.user)
    audit(membership, "research.competitor_added", competitor, name=name)
    return competitor


def add_claim(membership, client, *, kind, topic, text, source="", observed_on=None, competitor_pk=None):
    """A fact needs its source and the date it was seen. Without them it can only be a hypothesis (STR-002)."""
    require_client(membership, client)
    text, source = (text or "").strip(), (source or "").strip()
    if kind not in ClaimKind.values or topic not in Topic.values:
        raise DomainError("Choose the type and the subject.")
    if not text:
        raise DomainError("Write what was found.")
    if len(text) > 1000 or len(source) > 500:
        raise DomainError("The text is too long.")
    if kind == ClaimKind.FACT and not (source and observed_on):
        raise DomainError("A fact needs its source and the date it was seen. Without them, record it as a hypothesis.")
    if observed_on and observed_on > company_today(client.organization):
        raise DomainError("The date it was seen cannot be in the future.")
    competitor = None
    if competitor_pk:
        competitor = Competitor.objects.filter(client=client, pk=competitor_pk).first()
        if competitor is None:
            raise NotFound("Competitor not found.")
    claim = ResearchClaim.objects.create(
        organization=client.organization, client=client, kind=kind, topic=topic, text=text, source=source,
        observed_on=observed_on, competitor=competitor, created_by=membership.user)
    audit(membership, "research.claim_added", claim, kind=kind, topic=topic)
    return claim


def delete(membership, client, model, pk):
    """Hidden, never erased (DAT-007)."""
    require_client(membership, client)
    row = model.objects.filter(client=client, pk=pk).first()
    if row is None:
        raise NotFound("Record not found.")
    row.delete()
    audit(membership, "research.deleted", row, type=model.__name__)
