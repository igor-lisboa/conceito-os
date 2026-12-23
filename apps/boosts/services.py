"""Paid boosts ledger rules: visibility, create, edit, delete and the filtered list (DLV-076; BST-002, BST-006,
BST-009, BST-010; D-79, G-25).

The owner and account managers can use the ledger (MANAGE_BOOSTS). They see boosts of the clients they can see
(visible_clients, the client wall, SEC-017). Another client's boost is answered as not found (BST-009). Every
create, edit and delete is audited with ids and changed field names only (BST-010).
"""

from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.accounts.permissions import Capability, require_capability
from apps.clients.queries import visible_clients
from apps.core.audit import record_event
from apps.core.currency import Currency
from apps.core.exceptions import DomainError, NotFound

from .models import Boost, BoostMetric, BoostPhase, BoostResult, BoostStatus

BOOST_CREATED = "boosts.created"
BOOST_UPDATED = "boosts.updated"
BOOST_DELETED = "boosts.deleted"

THEME_MAX_LENGTH = 200
AUDIENCE_MAX_LENGTH = 200
DEFAULT_STATUS = BoostStatus.ANALYSIS.value


def _check_capability(membership):
    require_capability(membership, Capability.MANAGE_BOOSTS)


def visible_boosts(membership):
    """Boosts of the clients this membership can see, archived clients included (their boosts stay, BST spec)."""
    _check_capability(membership)
    return Boost.objects.filter(
        organization=membership.organization,
        client__in=visible_clients(membership, include_archived=True),
    )


def scoped_boost(membership, pk):
    boost = visible_boosts(membership).filter(pk=pk).first()
    if boost is None:
        raise NotFound("Boost not found.")
    return boost


def _client_for(membership, client_pk, current=None):
    """A client the person can see. An archived client is accepted only when it is the boost's current one."""
    if not client_pk:
        raise DomainError("Choose a client you can see.")
    try:
        client = visible_clients(membership, include_archived=True).filter(pk=client_pk).first()
    except (ValueError, ValidationError):
        client = None  # a malformed id is the same answer as an unknown one
    if client is None:
        raise DomainError("Choose a client you can see.")
    if client.archived_at is not None and (current is None or current.client_id != client.pk):
        raise DomainError("Choose a client you can see.")
    return client


def _check_choice(value, allowed, message):
    if value not in allowed:
        raise DomainError(message)


def _clean_values(membership, values, current=None):
    """Validate and normalise the typed values (BST-002, BST-003). Returns the clean values."""
    clean = dict(values)
    if not isinstance(clean.get("date"), date):
        raise DomainError("Enter the date.")
    clean["client"] = _client_for(membership, clean.pop("client_pk", None), current)
    _check_choice(clean.get("metric") or "", BoostMetric.values(), "Choose the metric.")
    clean["status"] = clean.get("status") or DEFAULT_STATUS
    _check_choice(clean["status"], BoostStatus.values(), "Choose the status.")
    clean["phase"] = clean.get("phase") or ""
    if clean["phase"]:
        _check_choice(clean["phase"], BoostPhase.values(), "Choose a phase from the list.")
    clean["result"] = clean.get("result") or ""
    if clean["result"]:
        _check_choice(clean["result"], BoostResult.values(), "Choose a result from the list.")
    for name in ("before", "after", "duration_days"):
        value = clean.get(name)
        if value is not None and value < 0:
            raise DomainError("Enter a whole number, zero or more.")
    for name in ("budget", "spent"):
        value = clean.get(name)
        if value is not None and value < 0:
            raise DomainError("Enter an amount of 0 or more.")
    for name in ("budget_currency", "spent_currency"):
        clean[name] = clean.get(name) or Currency.BRL.value
        _check_choice(clean[name], Currency.values(), "Choose a currency from the list.")
    clean["theme"] = (clean.get("theme") or "").strip()[:THEME_MAX_LENGTH]
    clean["audience"] = (clean.get("audience") or "").strip()[:AUDIENCE_MAX_LENGTH]
    clean["content_link"] = (clean.get("content_link") or "").strip()
    return clean


def _changed_fields(boost, clean):
    """The names of the fields whose value changes. Only names are audited (BST-010), never the text."""
    changed = []
    for name, value in clean.items():
        if name == "client":
            if boost.client_id != value.pk:
                changed.append(name)
        elif getattr(boost, name) != value:
            changed.append(name)
    return sorted(changed)


@transaction.atomic
def create_boost(membership, **values):
    _check_capability(membership)
    clean = _clean_values(membership, values)
    boost = Boost.objects.create(organization=membership.organization, **clean)
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=BOOST_CREATED,
        entity=boost,
        metadata={"metric": boost.metric, "status": boost.status},
    )
    return boost


@transaction.atomic
def update_boost(membership, pk, **values):
    boost = scoped_boost(membership, pk)
    clean = _clean_values(membership, values, current=boost)
    changed = _changed_fields(boost, clean)
    for name, value in clean.items():
        setattr(boost, name, value)
    boost.save()
    if changed:
        record_event(
            organization=membership.organization,
            actor=membership.user,
            action=BOOST_UPDATED,
            entity=boost,
            metadata={"fields": changed},
        )
    return boost


@transaction.atomic
def delete_boost(membership, pk):
    boost = scoped_boost(membership, pk)
    boost.delete()  # soft delete (DAT-007)
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=BOOST_DELETED,
        entity=boost,
        metadata={},
    )


def list_boosts(membership, year, month, client_pk=None):
    """The boosts of one month (BST-006), optionally of one client, ordered by date."""
    queryset = visible_boosts(membership).select_related("client").filter(date__year=year, date__month=month)
    if client_pk:
        queryset = queryset.filter(client_id=client_pk)
    return list(queryset.order_by("date", "id"))


def boost_clients(membership):
    """The clients offered in the list filter and in the form."""
    return visible_clients(membership)


