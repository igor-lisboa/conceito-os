from django.db import transaction
from django.utils import timezone

from apps.accounts.admin_view import is_saved_membership
from apps.accounts.permissions import Capability, require_capability
from apps.core.audit import record_event
from apps.core.exceptions import DomainError, NotFound
from apps.production.domain.content import (
    CLIENT_APPROVAL_ANY,
    CLIENT_APPROVAL_MINIMUM,
    CLIENT_APPROVAL_MODES,
)

from .models import NETWORK_CHOICES, Client, ClientAccess, ClientBriefing, ClientNetworkHandle
from .queries import approvers, visible_clients

CLIENT_CREATED = "client.created"
CLIENT_UPDATED = "client.updated"
BRIEFING_UPDATED = "briefing.updated"


def _approval_settings(required, mode, minimum, approver_count):
    """Check the approval rule (PRO-007, CLI-010). Returns the mode and the minimum to store.

    When client approval is off, the rule is only kept (it is hidden on the form), so it is not
    checked against the people with access. When it is on, in minimum mode the number runs from
    1 to the number of people with access to the client right now (CLI-010).
    """
    if not required:
        kept_mode = mode if mode in CLIENT_APPROVAL_MODES else CLIENT_APPROVAL_ANY
        kept_minimum = minimum if isinstance(minimum, int) and minimum >= 1 else 1
        return kept_mode, kept_minimum
    if mode not in CLIENT_APPROVAL_MODES:
        raise DomainError("Choose how many people must approve.")
    if mode != CLIENT_APPROVAL_MINIMUM:
        return mode, 1
    if not isinstance(minimum, int):
        raise DomainError("Enter how many people must approve.")
    if minimum < 1:
        raise DomainError("The number must be at least 1.")
    if approver_count == 0:
        raise DomainError("Add the people who can approve this client first, then choose a number.")
    if minimum > approver_count:
        raise DomainError("The number cannot be more than the people with access to this client.")
    return mode, minimum


def _ensure_unique_name(organization, name, *, exclude_pk=None):
    taken = Client.objects.filter(organization=organization, name=name)
    if exclude_pk is not None:
        taken = taken.exclude(pk=exclude_pk)
    if taken.exists():
        raise DomainError("A client with this name already exists.")


@transaction.atomic
def update_client(
    membership,
    client,
    *,
    name,
    client_approval_required,
    email="",
    approval_mode=CLIENT_APPROVAL_ANY,
    approval_minimum=1,
    contact_name="",
    phone="",
    niche="",
    logo_url="",
    company_name="",
    legal_name="",
    cnpj="",
    address="",
    cep="",
):
    """Change a client's name, contact email or approval rule (CLI-010, CLI-012). Changes are audited.

    Turning the approval off is allowed: content of that client then needs only the internal
    approval (PRO-014). Turning it on again puts it back under the client's approval.
    """
    require_capability(membership, Capability.CREATE_CLIENT)
    if not visible_clients(membership).filter(pk=client.pk).exists():
        raise NotFound("Client not found.")
    _ensure_unique_name(membership.organization, name, exclude_pk=client.pk)
    email = (email or "").strip().lower()
    approval_mode, approval_minimum = _approval_settings(
        client_approval_required, approval_mode, approval_minimum, approver_count=approvers(client).count()
    )

    new_values = {
        "name": name,
        "email": email,
        "contact_name": (contact_name or "").strip(),
        "phone": (phone or "").strip(),
        "niche": (niche or "").strip(),
        "company_name": (company_name or "").strip(),
        "legal_name": (legal_name or "").strip(),
        "cnpj": (cnpj or "").strip(),
        "address": (address or "").strip(),
        "cep": (cep or "").strip(),
        "logo_url": (logo_url or "").strip(),
        "client_approval_required": client_approval_required,
        "approval_mode": approval_mode,
        "approval_minimum": approval_minimum,
    }
    changes = {
        field: {"from": getattr(client, field), "to": value}
        for field, value in new_values.items()
        if getattr(client, field) != value
    }
    if not changes:
        return client

    for field, value in new_values.items():
        setattr(client, field, value)
    client.save(update_fields=list(new_values))
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=CLIENT_UPDATED,
        entity=client,
        metadata={"changes": changes},
    )
    return client


@transaction.atomic
def create_client(
    membership,
    *,
    name,
    client_approval_required=True,
    email="",
    approval_mode=CLIENT_APPROVAL_ANY,
    approval_minimum=1,
    contact_name="",
    phone="",
    niche="",
    logo_url="",
    company_name="",
    legal_name="",
    cnpj="",
    address="",
    cep="",
):
    """Create a client and give the creator access to it, so they can see what they made."""
    require_capability(membership, Capability.CREATE_CLIENT)
    _ensure_unique_name(membership.organization, name)
    # A new client has no one who can approve yet, so minimum mode is refused until people are added.
    approval_mode, approval_minimum = _approval_settings(
        client_approval_required, approval_mode, approval_minimum, approver_count=0
    )

    client = Client.objects.create(
        organization=membership.organization,
        name=name,
        email=(email or "").strip().lower(),
        contact_name=(contact_name or "").strip(),
        phone=(phone or "").strip(),
        niche=(niche or "").strip(),
        company_name=(company_name or "").strip(),
        legal_name=(legal_name or "").strip(),
        cnpj=(cnpj or "").strip(),
        address=(address or "").strip(),
        cep=(cep or "").strip(),
        logo_url=(logo_url or "").strip(),
        client_approval_required=client_approval_required,
        approval_mode=approval_mode,
        approval_minimum=approval_minimum,
    )
    if is_saved_membership(membership):  # a platform-administrator view has no saved membership to link (D-49)
        ClientAccess.objects.create(organization=membership.organization, client=client, membership=membership)
    ClientBriefing.objects.create(organization=membership.organization, client=client)

    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=CLIENT_CREATED,
        entity=client,
        metadata={"name": name},
    )
    return client


CLIENT_ARCHIVED = "client.archived"


@transaction.atomic
def archive_client(membership, client):
    """Hide a client from the lists and stop new content for it. Its history is kept."""
    require_capability(membership, Capability.ARCHIVE_CLIENT)
    if not visible_clients(membership).filter(pk=client.pk).exists():
        raise NotFound("Client not found.")
    if client.archived_at is not None:
        return client

    client.archived_at = timezone.now()
    client.save(update_fields=["archived_at"])
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=CLIENT_ARCHIVED,
        entity=client,
        metadata={},
    )
    return client


@transaction.atomic
def update_briefing(membership, client, **fields):
    """Save briefing answers. `fields` must be names of ClientBriefing text fields."""
    require_capability(membership, Capability.EDIT_BRIEFING)
    if not visible_clients(membership).filter(pk=client.pk).exists():
        raise NotFound("Client not found.")

    briefing = client.briefing
    for name, value in fields.items():
        setattr(briefing, name, value)
    briefing.save()

    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=BRIEFING_UPDATED,
        entity=briefing,
        metadata={"fields": sorted(fields)},
    )
    return briefing


CLIENT_RESTORED = "client.restored"
CLIENT_ADMIN_UPDATED = "client.administrative_updated"
NETWORK_HANDLES_UPDATED = "client.network_handles_updated"

# A handle is letters, digits, dots, underscores and hyphens; the leading "@" is optional (CLI-016).
HANDLE_MAX_LENGTH = 60
ADMIN_FIELDS = (
    "plan",
    "monthly_fee",
    "starts_on",
    "contract_months",
    "due_day",
    "contract",
    "admin_notes",
)


def _clean_handle(value):
    handle = (value or "").strip().removeprefix("@")
    if not handle:
        return ""
    if len(handle) > HANDLE_MAX_LENGTH or not all(ch.isalnum() or ch in "._-" for ch in handle):
        raise DomainError("Enter the handle without spaces: letters, numbers, dots, underscores or hyphens.")
    return handle


@transaction.atomic
def update_client_networks(membership, client, handles):
    """Save the social networks tab (CLI-016). `handles` maps a network to (enabled, handle).

    Only the handles change; no password or token is accepted here (SEC-014). A checked network
    must have a handle.
    """
    require_capability(membership, Capability.CREATE_CLIENT)
    if not visible_clients(membership).filter(pk=client.pk).exists():
        raise NotFound("Client not found.")
    known = {network for network, _label in NETWORK_CHOICES}
    if set(handles) - known:
        raise DomainError("Unknown social network.")

    current = {row.network: row for row in ClientNetworkHandle.objects.filter(client=client)}
    changes = {}
    for network in sorted(known):
        enabled, raw_handle = handles.get(network, (False, ""))
        handle = _clean_handle(raw_handle)
        if enabled and not handle:
            raise DomainError("Enter the handle of each checked network.")
        row = current.get(network)
        before = {"enabled": row.enabled, "handle": row.handle} if row else {"enabled": False, "handle": ""}
        after = {"enabled": bool(enabled), "handle": handle if enabled else ""}
        if before != after:
            changes[network] = {"from": before, "to": after}
            if row is None:
                row = ClientNetworkHandle(organization=membership.organization, client=client, network=network)
            row.enabled, row.handle = after["enabled"], after["handle"]
            row.save()
    if changes:
        record_event(
            organization=membership.organization,
            actor=membership.user,
            action=NETWORK_HANDLES_UPDATED,
            entity=client,
            metadata={"changes": changes},
        )
    return client


@transaction.atomic
def update_client_admin(membership, client, *, active=True, **fields):
    """Save the Administrative tab (CLI-017): owner only, checked here as well as in the page.

    `active` False archives the client and True restores it; nothing is deleted (CLI-005, G-31).
    """
    require_capability(membership, Capability.EDIT_CLIENT_ADMIN)
    if not visible_clients(membership, include_archived=True).filter(pk=client.pk).exists():
        raise NotFound("Client not found.")
    unknown = set(fields) - set(ADMIN_FIELDS)
    if unknown:
        raise DomainError("Unknown administrative field.")
    due_day = fields.get("due_day")
    if due_day is not None and not 1 <= due_day <= 31:
        raise DomainError("The due day must be between 1 and 31.")
    contract_months = fields.get("contract_months")
    if contract_months is not None and contract_months < 1:
        raise DomainError("The contract period must be at least 1 month.")
    monthly_fee = fields.get("monthly_fee")
    if monthly_fee is not None and monthly_fee < 0:
        raise DomainError("The monthly fee cannot be negative.")

    text_fields = {"plan", "contract", "admin_notes"}
    new_values = {
        name: ((value or "").strip() if name in text_fields else value) for name, value in fields.items()
    }
    changes = {
        name: {"from": str(getattr(client, name)), "to": str(value)}
        for name, value in new_values.items()
        if getattr(client, name) != value
    }
    was_active = client.archived_at is None
    if was_active != bool(active):
        changes["active"] = {"from": was_active, "to": bool(active)}

    if not changes:
        return client
    for name, value in new_values.items():
        setattr(client, name, value)
    client.save(update_fields=list(new_values))
    if was_active and not active:
        archive_client(membership, client)
    elif not was_active and active:
        client.archived_at = None
        client.save(update_fields=["archived_at"])
        record_event(
            organization=membership.organization,
            actor=membership.user,
            action=CLIENT_RESTORED,
            entity=client,
            metadata={},
        )
    if any(name != "active" for name in changes):
        record_event(
            organization=membership.organization,
            actor=membership.user,
            action=CLIENT_ADMIN_UPDATED,
            entity=client,
            metadata={"changes": {k: v for k, v in changes.items() if k != "active"}},
        )
    return client
