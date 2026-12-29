from django.db import transaction
from django.utils import timezone

from apps.accounts.admin_view import is_saved_membership
from apps.accounts.permissions import Capability, require_capability
from apps.core.audit import record_event
from apps.core.currency import Currency
from apps.core.exceptions import DomainError, NotFound
from apps.onboarding.services import start_onboarding_for_new_client
from apps.production.domain.content import (
    CLIENT_APPROVAL_ANY,
    CLIENT_APPROVAL_MINIMUM,
    CLIENT_APPROVAL_MODES,
)

from .models import (
    NETWORK_CHOICES,
    XRAY_DONE,
    XRAY_IN_PROGRESS,
    XRAY_TODO,
    BrandXray,
    Client,
    ClientAccess,
    ClientBriefing,
    ClientNetworkHandle,
    XrayActionItem,
)
from .queries import approvers, visible_clients

CLIENT_CREATED = "client.created"
CLIENT_UPDATED = "client.updated"
BRIEFING_UPDATED = "briefing.updated"


def _approval_settings(required, mode, minimum, approver_count, without_login=False):
    """Check the approval rule (PRO-007, CLI-010). Returns the mode and the minimum to store.

    When client approval is off, the rule is only kept (it is hidden on the form), so it is not
    checked against the people with access. When it is on, in minimum mode the number runs from
    1 to the number of people with access to the client right now (CLI-010).
    """
    if not required:
        kept_mode = mode if mode in CLIENT_APPROVAL_MODES else CLIENT_APPROVAL_ANY
        kept_minimum = minimum if isinstance(minimum, int) and minimum >= 1 else 1
        return kept_mode, kept_minimum
    if without_login:
        # One approval decides without login, so the rule is fixed at one approval (CLI-018).
        return CLIENT_APPROVAL_ANY, 1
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


def _check_link_days(link_expires, days):
    """The approval link lasts 1 to 365 days when it expires (CLI-018, D-62)."""
    if link_expires and (not isinstance(days, int) or not 1 <= days <= 365):
        raise DomainError("The approval link must be valid from 1 to 365 days.")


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
    postal_code="",
    country="BR",
    approval_without_login=False,
    link_expires=True,
    link_valid_days=30,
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
        client_approval_required,
        approval_mode,
        approval_minimum,
        approver_count=approvers(client).count(),
        without_login=approval_without_login,
    )
    _check_link_days(link_expires, link_valid_days)

    new_values = {
        "name": name,
        "email": email,
        "contact_name": (contact_name or "").strip(),
        "phone": (phone or "").strip(),
        "niche": (niche or "").strip(),
        "company_name": (company_name or "").strip(),
        "legal_name": (legal_name or "").strip(),
        "cnpj": (cnpj or "").strip(),
        "country": (country or "BR").strip().upper(),
        "address": (address or "").strip(),
        "postal_code": (postal_code or "").strip(),
        "logo_url": (logo_url or "").strip(),
        "client_approval_required": client_approval_required,
        "approval_mode": approval_mode,
        "approval_minimum": approval_minimum,
        "approval_without_login": bool(approval_without_login) and bool(client_approval_required),
        "link_expires": bool(link_expires),
        "link_valid_days": link_valid_days,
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
    postal_code="",
    country="BR",
    approval_without_login=False,
    link_expires=True,
    link_valid_days=30,
):
    """Create a client and give the creator access to it, so they can see what they made."""
    require_capability(membership, Capability.CREATE_CLIENT)
    _ensure_unique_name(membership.organization, name)
    # A new client has no one who can approve yet, so minimum mode is refused until people are added.
    approval_mode, approval_minimum = _approval_settings(
        client_approval_required,
        approval_mode,
        approval_minimum,
        approver_count=0,
        without_login=approval_without_login,
    )
    _check_link_days(link_expires, link_valid_days)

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
        country=(country or "BR").strip().upper(),
        address=(address or "").strip(),
        postal_code=(postal_code or "").strip(),
        logo_url=(logo_url or "").strip(),
        client_approval_required=client_approval_required,
        approval_mode=approval_mode,
        approval_minimum=approval_minimum,
        approval_without_login=bool(approval_without_login) and bool(client_approval_required),
        link_expires=bool(link_expires),
        link_valid_days=link_valid_days,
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
    start_onboarding_for_new_client(membership, client)  # ONB-017: a new client starts its onboarding checklist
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

# A handle is letters, digits, dots, underscores and hyphens; the leading "@" is optional (CLI-016). WhatsApp uses
# the phone number, so a leading "+" is accepted too.
HANDLE_MAX_LENGTH = 60
ADMIN_FIELDS = (
    "plan",
    "monthly_fee",
    "fee_currency",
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
    if len(handle) > HANDLE_MAX_LENGTH or not all(ch.isalnum() or ch in "._-" for ch in handle.removeprefix("+")):
        raise DomainError("Enter the handle without spaces: letters, numbers, dots, underscores or hyphens.")
    return handle


@transaction.atomic
def update_client_networks(membership, client, accounts):
    """Save the social networks tab (CLI-016, CLI-027). `accounts` maps a network to [(row id or "", handle)].

    A row with an id is renamed in place, so the posts made for it follow. A row left out, or left empty, comes off the
    client but keeps its name for those posts. No password or token is accepted here (SEC-014).
    """
    require_capability(membership, Capability.CREATE_CLIENT)
    if not visible_clients(membership).filter(pk=client.pk).exists():
        raise NotFound("Client not found.")
    known = {network for network, _label in NETWORK_CHOICES}
    if set(accounts) - known:
        raise DomainError("Unknown social network.")

    changes = {}
    for network in sorted(known):
        rows = {str(row.pk): row for row in ClientNetworkHandle.objects.filter(client=client, network=network)}
        before = sorted(row.handle for row in rows.values() if row.enabled)
        after = _save_network_accounts(membership, client, network, rows, accounts.get(network, []))
        if before != after:
            changes[network] = {"from": before, "to": after}
    if changes:
        record_event(
            organization=membership.organization,
            actor=membership.user,
            action=NETWORK_HANDLES_UPDATED,
            entity=client,
            metadata={"changes": changes},
        )
    return client


def _save_network_accounts(membership, client, network, rows, typed):
    """Save the accounts of one network and return their handles, sorted."""
    wanted = {}  # handle in lower case -> (row id, handle): the same handle twice is one account
    for row_id, raw_handle in typed:
        handle = _clean_handle(raw_handle)
        if row_id and row_id not in rows:
            raise DomainError("Unknown social network account.")
        if handle:
            wanted.setdefault(handle.lower(), (row_id, handle))

    by_handle = {row.handle.lower(): row for row in rows.values() if row.handle}
    kept = []
    for key, (row_id, handle) in wanted.items():
        # An account that was here before comes back as itself, with its posts.
        row = by_handle.get(key) or rows.get(row_id)
        if row is None or row in kept:
            row = ClientNetworkHandle(organization=membership.organization, client=client, network=network)
        row.handle, row.enabled = handle, True
        kept.append(row)
    for row in rows.values():
        if row not in kept and row.enabled:
            row.enabled = False
            row.save()
    for row in kept:
        row.save()
    return sorted(row.handle for row in kept)


def _validate_admin_fields(fields):
    """The administrative values the service accepts (CLI-017). Raises DomainError with the first problem."""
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
    if "fee_currency" in fields and fields["fee_currency"] not in {code.value for code in Currency}:
        raise DomainError("Unknown currency.")


def _sync_finance(membership, client, *, was_active, active, old_fee, old_currency, old_due_day,
                  fee_effective_month, fee_on_inactive):
    """Send the fee rule to Finance and answer the deactivation question (CLI-019, FIN-016 to FIN-018)."""
    from apps.finance import client_fee  # Finance reads the client; imported here to avoid a cycle

    if was_active and not active and client_fee.future_fee_entries(membership, client).exists():
        client_fee.decide_future_fee_entries(membership, client, fee_on_inactive)
    if active:
        client_fee.apply_client_fee(
            membership,
            client,
            old_fee=old_fee,
            old_currency=old_currency,
            old_due_day=old_due_day,
            new_fee=client.monthly_fee,
            new_currency=client.fee_currency,
            new_starts_on=client.starts_on,
            new_due_day=client.due_day,
            effective_month=fee_effective_month,
        )


def _set_archived(membership, client, *, was_active, active):
    """Archive a client when it is turned off, and restore it when it is turned back on (CLI-005, G-31)."""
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


@transaction.atomic
def update_client_admin(membership, client, *, active=True, fee_effective_month=None, fee_on_inactive=None,
                        **fields):
    """Save the Administrative tab (CLI-017): owner only, checked here as well as in the page.

    `active` False archives the client and True restores it; nothing is deleted (CLI-005, G-31).
    The fee rule goes to Finance (CLI-019, FIN-016 to FIN-018). `fee_effective_month` is the month from which a
    changed fee applies; `fee_on_inactive` ("keep" or "remove") is required when the client has future fee entries.
    """
    require_capability(membership, Capability.EDIT_CLIENT_ADMIN)
    if not visible_clients(membership, include_archived=True).filter(pk=client.pk).exists():
        raise NotFound("Client not found.")
    _validate_admin_fields(fields)

    text_fields = {"plan", "contract", "admin_notes"}
    new_values = {name: ((value or "").strip() if name in text_fields else value) for name, value in fields.items()}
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

    old_fee, old_currency, old_due_day = client.monthly_fee, client.fee_currency, client.due_day
    for name, value in new_values.items():
        setattr(client, name, value)
    client.save(update_fields=list(new_values))
    _sync_finance(
        membership, client, was_active=was_active, active=active, old_fee=old_fee, old_currency=old_currency,
        old_due_day=old_due_day, fee_effective_month=fee_effective_month, fee_on_inactive=fee_on_inactive,
    )
    _set_archived(membership, client, was_active=was_active, active=active)
    if any(name != "active" for name in changes):
        record_event(
            organization=membership.organization,
            actor=membership.user,
            action=CLIENT_ADMIN_UPDATED,
            entity=client,
            metadata={"changes": {k: v for k, v in changes.items() if k != "active"}},
        )
    return client


BRAND_XRAY_UPDATED = "brand_xray.updated"
XRAY_ITEM_ADDED = "brand_xray.item_added"
XRAY_ITEM_MOVED = "brand_xray.item_moved"
XRAY_ITEM_DELETED = "brand_xray.item_deleted"
XRAY_CARD_FIELDS = ("diagnosis", "persona", "competition", "objective", "tone_of_voice")
XRAY_ITEM_MAX_LENGTH = 200
NEXT_XRAY_STATUS = {XRAY_TODO: XRAY_IN_PROGRESS, XRAY_IN_PROGRESS: XRAY_DONE, XRAY_DONE: XRAY_TODO}


def _visible_client_for_xray(membership, client):
    """The X-ray belongs to a client the person can see (CLI-020, CLI-023); anything else is not found."""
    if not visible_clients(membership).filter(pk=client.pk).exists():
        raise NotFound("Client not found.")


def brand_xray_of(client):
    """The client's X-ray, or None before anyone has written on it (the page then shows empty cards)."""
    return BrandXray.objects.filter(client=client).first()


@transaction.atomic
def update_brand_xray(membership, client, **fields):
    """Save the five X-ray cards (CLI-020, CLI-023). Editing needs the briefing permission; changes are audited."""
    require_capability(membership, Capability.EDIT_BRIEFING)
    _visible_client_for_xray(membership, client)
    unknown = set(fields) - set(XRAY_CARD_FIELDS)
    if unknown:
        raise DomainError("Unknown X-ray card.")
    xray, _created = BrandXray.objects.get_or_create(client=client, defaults={"organization": membership.organization})
    changes = {
        name: {"from": getattr(xray, name), "to": (value or "").strip()}
        for name, value in fields.items()
        if (value or "").strip() != getattr(xray, name)
    }
    if not changes:
        return xray
    for name, change in changes.items():
        setattr(xray, name, change["to"])
    xray.save(update_fields=[*changes, "updated_at"])
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=BRAND_XRAY_UPDATED,
        entity=xray,
        metadata={"changes": changes},
    )
    return xray


@transaction.atomic
def add_xray_action(membership, client, text):
    """Add an item to the action plan, To do (CLI-021)."""
    require_capability(membership, Capability.EDIT_BRIEFING)
    _visible_client_for_xray(membership, client)
    text = (text or "").strip()
    if not text:
        raise DomainError("Write what the action is.")
    if len(text) > XRAY_ITEM_MAX_LENGTH:
        raise DomainError("The action is too long: 200 characters at most.")
    xray, _created = BrandXray.objects.get_or_create(client=client, defaults={"organization": membership.organization})
    last = xray.action_items.order_by("-position").values_list("position", flat=True).first() or 0
    item = XrayActionItem.objects.create(organization=membership.organization, xray=xray, text=text, position=last + 1)
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=XRAY_ITEM_ADDED,
        entity=item,
        metadata={"text": text},
    )
    return item


@transaction.atomic
def cycle_xray_action(membership, item):
    """One click: To do -> In progress -> Done -> To do (CLI-021). Audited with from and to."""
    require_capability(membership, Capability.EDIT_BRIEFING)
    _visible_client_for_xray(membership, item.xray.client)
    before = item.status
    item.status = NEXT_XRAY_STATUS[before]
    item.save(update_fields=["status"])
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=XRAY_ITEM_MOVED,
        entity=item,
        metadata={"from": before, "to": item.status},
    )
    return item


@transaction.atomic
def delete_xray_action(membership, item):
    """Remove an item from the action plan (CLI-021). The deletion is audited with its text."""
    require_capability(membership, Capability.EDIT_BRIEFING)
    _visible_client_for_xray(membership, item.xray.client)
    text = item.text
    organization = membership.organization
    item.delete()
    record_event(
        organization=organization,
        actor=membership.user,
        action=XRAY_ITEM_DELETED,
        entity=organization,
        metadata={"text": text},
    )
