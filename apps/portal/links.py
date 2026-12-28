"""Client approval links (DLV-040, POR-019, POR-020, POR-022, SEC-018, SEC-019, EVT-007, G-09, G-29).

Team side: create, copy, regenerate, revoke and the history. Visit side: `find_valid_link` is the only
lookup a link page may use, so a revoked, expired or unknown token gets the same answer (None).
The link page, its invalid state and the access log are DLV-041 (`link_views.py`); the review page itself is DLV-042.
"""

import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.permissions import Capability, require_capability
from apps.core.audit import record_event
from apps.core.exceptions import DomainError

from .models import ApprovalLink, ApprovalLinkAccess

STATUS_ACTIVE = "active"
STATUS_EXPIRED = "expired"
STATUS_REVOKED = "revoked"

# 32 random bytes (256 bits): above the 128 bits SEC-018 asks for.
TOKEN_BYTES = 32


def _hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def expires_at(link, client):
    """When the link stops working, or None when the client's link does not expire (POR-020).

    Counted from the link's creation with the client's current number of days, so a change applies to the active link.
    """
    if not client.link_expires:
        return None
    return link.created_at + timedelta(days=client.link_valid_days)


def status_of(link, client, now=None):
    now = now or timezone.now()
    if link.revoked_at is not None:
        return STATUS_REVOKED
    expiry = expires_at(link, client)
    if expiry is not None and now >= expiry:
        return STATUS_EXPIRED
    return STATUS_ACTIVE


def _unrevoked(client):
    return ApprovalLink.objects.filter(client=client, revoked_at__isnull=True)


def _revoke(link, membership, now):
    link.revoked_at = now
    link.revoked_by = membership.user
    link.save(update_fields=["revoked_at", "revoked_by"])
    record_event(
        organization=membership.organization, actor=membership.user, action="approval_link.revoked",
        entity=link, metadata={"client": str(link.client_id)},
    )


def _issue(membership, client):
    """A new link. The token is returned once to the caller; only its hash and its encrypted copy are stored."""
    token = secrets.token_urlsafe(TOKEN_BYTES)
    link = ApprovalLink.objects.create(
        organization=client.organization,
        client=client,
        token_hash=_hash(token),
        token=token,
        created_by=membership.user,
    )
    record_event(
        organization=membership.organization, actor=membership.user, action="approval_link.created",
        entity=link, metadata={"client": str(client.pk)},
    )
    return link


@transaction.atomic
def create_link(membership, client):
    """One active link per client (DAT-016). A link that already works is copied, not replaced."""
    require_capability(membership, Capability.MANAGE_APPROVAL_LINKS)
    now = timezone.now()
    current = _unrevoked(client).first()
    if current is not None and status_of(current, client, now) == STATUS_ACTIVE:
        raise DomainError("This client already has an active link. Copy it, or create a new one to replace it.")
    if current is not None:
        _revoke(current, membership, now)  # an expired one is replaced
    return _issue(membership, client)


@transaction.atomic
def regenerate_link(membership, client):
    """A new link; the old one stops working at once (POR-019, DAT-016)."""
    require_capability(membership, Capability.MANAGE_APPROVAL_LINKS)
    now = timezone.now()
    for old in _unrevoked(client):
        _revoke(old, membership, now)
    return _issue(membership, client)


@transaction.atomic
def revoke_link(membership, client):
    require_capability(membership, Capability.MANAGE_APPROVAL_LINKS)
    current = _unrevoked(client).first()
    if current is None:
        raise DomainError("This client has no link to revoke.")
    _revoke(current, membership, timezone.now())
    return current


def site_origin(request=None):
    """The scheme and host the link address is built from (D-155).

    With a request, the request's own host: Django checks it against ALLOWED_HOSTS (get_host raises for any other)
    and the scheme comes from SECURE_PROXY_SSL_HEADER. The proxy's forwarded host is not trusted, because
    USE_X_FORWARDED_HOST is not set. Without a request (a background job or a management command), the
    SITE_URL setting is the fallback (Claude's call, D-155).
    """
    if request is None:
        return settings.SITE_URL
    return f"{request.scheme}://{request.get_host()}"


def link_url(link, request=None):
    """The address to copy. The team can always copy the active link again (G-29).

    The link page at this address is `link_views.LinkReviewView` (DLV-041); the review page is DLV-042.
    """
    return f"{site_origin(request)}/review/{link.token}/"


def history(membership, client):
    """Every link of the client, newest first, with its status (POR-022). Only for people who may manage links."""
    require_capability(membership, Capability.MANAGE_APPROVAL_LINKS)
    now = timezone.now()
    links = ApprovalLink.objects.filter(client=client).select_related("created_by", "revoked_by")
    return [(link, status_of(link, client, now)) for link in links]


def history_links(membership, client):
    """The client's links, newest first, as a queryset to page through (POR-022). Status is added to each page."""
    require_capability(membership, Capability.MANAGE_APPROVAL_LINKS)
    return ApprovalLink.objects.filter(client=client).select_related("created_by", "revoked_by").order_by(
        "-created_at", "-id"
    )


def with_status(links, client):
    """(link, status) pairs for one page of links."""
    now = timezone.now()
    return [(link, status_of(link, client, now)) for link in links]


def find_valid_link(token, now=None):
    """The link for a token a visitor sent, or None when it is unknown, revoked, expired or its client is archived.

    None is the only answer for all four cases, so nothing can be learned by guessing (SEC-019, POR-021).
    """
    if not token:
        return None
    link = ApprovalLink.objects.select_related("client").filter(token_hash=_hash(token)).first()
    if link is None or link.client.archived_at is not None:
        return None
    if status_of(link, link.client, now) != STATUS_ACTIVE:
        return None
    return link


def record_access(link, *, address, user_agent, typed_name=""):
    """One opening of a valid link page (POR-017, SEC-021). Append-only; the token is never written."""
    return ApprovalLinkAccess.objects.create(
        organization=link.organization,
        approval_link=link,
        ip_address=address[:45],
        user_agent=user_agent[:300],
        typed_name=typed_name[:160],
    )


def access_log(membership, client):
    """Every opening of any link of the client, newest first, as a queryset to page through (POR-022, SEC-021)."""
    require_capability(membership, Capability.MANAGE_APPROVAL_LINKS)
    return ApprovalLinkAccess.objects.filter(approval_link__client=client).select_related(
        "approval_link"
    ).order_by("-at", "-id")


def recent_accesses(membership, client, limit=50):
    """The latest openings of any link of the client (POR-022). Only for people who may manage links (SEC-021)."""
    require_capability(membership, Capability.MANAGE_APPROVAL_LINKS)
    return list(
        ApprovalLinkAccess.objects.filter(approval_link__client=client)
        .select_related("approval_link")[:limit]
    )
