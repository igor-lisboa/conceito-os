"""The life of a strategy or identity version: draft, sent to the client, answered (STR-004, BRD-007, DAT-005; D-206).

The two documents have different content and the same rules, so the rules are written once. `Document` says what is
different. Only a draft changes. Sending is the internal approval, by an owner or account manager. The client never
sees a draft.
"""

from collections.abc import Callable
from dataclasses import dataclass

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Membership
from apps.accounts.permissions import Capability, require_capability
from apps.accounts.roles import Role
from apps.clients.queries import approvers, visible_clients
from apps.core.exceptions import DomainError, NotFound
from apps.notifications.adapters import DjangoNotifier

from .access import audit, require_client
from .models import VersionState


@dataclass(frozen=True)
class Document:
    code: str  # "strategy" or "identity": in the address, in the audit log and in the notifications
    model: type
    clean: Callable  # what was typed -> the content that is kept
    check: Callable  # raises DomainError when the content cannot go to the client yet
    route: str  # the team's page


def versions_of(membership, client, document):
    require_client(membership, client)
    return document.model.objects.filter(client=client).select_related("sent_by", "answered_by", "recorded_by")


def version_of(membership, client, document, pk):
    version = versions_of(membership, client, document).filter(pk=pk).first()
    if version is None:
        raise NotFound("Version not found.")
    return version


def approved(client, document):
    """The version in use: the last one the client approved."""
    return document.model.objects.filter(client=client, state=VersionState.APPROVED).first()


@transaction.atomic
def start(membership, client, document):
    """A new draft with the text of the last version. The earlier versions stay as they were."""
    require_client(membership, client)
    last = document.model.objects.select_for_update().filter(client=client).first()
    if last and last.state == VersionState.DRAFT:
        raise DomainError("There is already a draft. Finish it before you start another version.")
    version = document.model.objects.create(
        organization=client.organization, client=client, number=last.number + 1 if last else 1,
        content=last.content if last else {}, created_by=membership.user)
    audit(membership, f"{document.code}.started", version, number=version.number)
    return version


def _locked(document, client, pk):
    version = document.model.objects.select_for_update().filter(client=client, pk=pk).first()
    if version is None:
        raise NotFound("Version not found.")
    return version


@transaction.atomic
def save(membership, client, document, pk, given, revision):
    require_client(membership, client)
    version = _locked(document, client, pk)
    if version.state != VersionState.DRAFT:
        raise DomainError("This version was already sent. Start a new version to change it.")
    if str(version.revision) != str(revision):
        raise DomainError("Someone else saved this draft while you were writing. Copy your text and open it again.")
    version.content = document.clean(given)
    version.revision += 1
    version.save(update_fields=["content", "revision", "updated_at"])
    audit(membership, f"{document.code}.saved", version, number=version.number)
    return version


@transaction.atomic
def send(membership, client, document, pk):
    """The internal approval (owner or account manager) and the client's turn, in one step."""
    require_client(membership, client, Capability.APPROVE_INTERNAL)
    version = _locked(document, client, pk)
    if version.state != VersionState.DRAFT:
        raise DomainError("This version was already sent. Start a new version to change it.")
    document.check(version.content)
    version.state, version.sent_by, version.sent_at = VersionState.SENT, membership.user, timezone.now()
    version.save(update_fields=["state", "sent_by", "sent_at", "updated_at"])
    audit(membership, f"{document.code}.sent", version, number=version.number)
    DjangoNotifier().notify_users(
        users=get_user_model().objects.filter(pk__in=approvers(client).values("user_id")),
        kind=f"{document.code}_sent", organization_id=client.organization_id, title=client.name,
        actor_user_id=membership.user_id, event_key=f"{document.code}_sent:{version.pk}",
        url=f"{reverse('portal_strategy')}?client={client.pk}",
    )
    return version


def for_client(membership, client, document):
    """What the client's people see: the versions sent to them, newest first. Never a draft."""
    require_capability(membership, Capability.ACCESS_PORTAL)
    if not visible_clients(membership).filter(pk=client.pk).exists():
        raise NotFound("Client not found.")
    return document.model.objects.filter(client=client).exclude(state=VersionState.DRAFT)


def _answer(document, client, pk, *, approve, comment, direction, **who):
    version = _locked(document, client, pk)
    last_sent = document.model.objects.filter(client=client).exclude(state=VersionState.DRAFT).first()
    if version.state == VersionState.DRAFT:
        raise NotFound("Version not found.")
    if version.state != VersionState.SENT or version != last_sent:
        raise DomainError("This version is no longer waiting for an answer.")
    comment = (comment or "").strip()
    if not approve and not comment:
        raise DomainError("Write what you want to change.")
    if len(comment) > 2000:
        raise DomainError("The text is too long.")
    directions = version.content.get("directions") or []
    if approve and directions:
        if len(directions) == 1:
            direction = 0
        if str(direction) not in {str(index) for index in range(len(directions))}:
            raise DomainError("Choose one of the visual directions.")
        version.chosen_direction = int(direction)
    version.state = VersionState.APPROVED if approve else VersionState.RETURNED
    version.answer_comment, version.answered_at = comment, timezone.now()
    for name, value in who.items():
        setattr(version, name, value)
    version.save()
    return version


@transaction.atomic
def answer(membership, client, document, pk, *, approve, comment="", direction=None):
    """The client's own answer, in the portal."""
    require_capability(membership, Capability.CLIENT_APPROVE)
    if not for_client(membership, client, document).filter(pk=pk).exists():
        raise NotFound("Version not found.")
    version = _answer(document, client, pk, approve=approve, comment=comment, direction=direction,
                      answered_by=membership.user)
    audit(membership, f"{document.code}.{version.state}", version, number=version.number)
    team = Membership.objects.filter(organization=client.organization).filter(
        Q(role=Role.OWNER.value)
        | Q(role=Role.ACCOUNT_MANAGER.value, client_accesses__client=client, client_accesses__deleted_at__isnull=True))
    DjangoNotifier().notify_users(
        users=get_user_model().objects.filter(pk__in=team.values("user_id")),
        kind=f"{document.code}_{version.state}", organization_id=client.organization_id, title=client.name,
        actor_user_id=membership.user_id, event_key=f"{document.code}_answer:{version.pk}",
        url=reverse(document.route, args=[client.pk]),
    )
    return version


@transaction.atomic
def record_answer(membership, client, document, pk, *, approve, name, evidence, comment="", direction=None):
    """The client answered outside the platform. Who answered and how it was given are required (as in PRO-009)."""
    require_client(membership, client, Capability.APPROVE_INTERNAL)
    name, evidence = (name or "").strip(), (evidence or "").strip()
    if not name or not evidence:
        raise DomainError("Enter who answered and how the answer was given.")
    if len(name) > 160 or len(evidence) > 500:
        raise DomainError("The text is too long.")
    version = _answer(document, client, pk, approve=approve, comment=comment, direction=direction,
                      answered_name=name, recorded_by=membership.user, evidence=evidence)
    audit(membership, f"{document.code}.{version.state}", version, number=version.number, manual=True)
    return version
