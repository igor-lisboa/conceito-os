"""Team management: invite people by email and remove their access.

Invitations reuse Django's password reset machinery: the invited person gets a link
to set their own password. Removing a membership takes effect on the very next
request, because the membership is looked up on every request (accounts/middleware.py).

These functions take the acting Membership (this is the simple style used by
accounts and clients; see docs/architecture.md).
"""

import logging
import uuid

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import transaction

from apps.clients.models import Client, ClientAccess
from apps.core.audit import record_event
from apps.core.exceptions import DomainError
from apps.emails.services import forget_person

from . import activation
from .models import Membership, MFADevice, Organization
from .permissions import Capability, require_capability
from .roles import Role
from .sessions import end_user_sessions

User = get_user_model()
logger = logging.getLogger(__name__)

MEMBER_INVITED = "member.invited"
ACTIVATION_RESENT = "member.activation_resent"
MEMBER_REMOVED = "member.removed"
MEMBER_RESTORED = "member.restored"
MEMBER_ANONYMIZED = "person.anonymized"
ORGANIZATION_CREATED = "organization.created"
MEMBER_CRM_ACCESS_CHANGED = "member.crm_access_changed"
MEMBER_UPDATED = "member.updated"
INVITATION_LANGUAGE = "pt-br"
# Anonymized accounts get an address in a reserved domain, so they can never receive mail.
ANONYMOUS_DOMAIN = "anonymized.invalid"


@transaction.atomic
def invite_member(membership, *, email, role, client_ids=(), crm_access=False):
    """Add a person to the organization. Creates the account if the email is new."""
    require_capability(membership, Capability.MANAGE_TEAM)
    email = email.strip().lower()
    organization = membership.organization

    user = User.objects.filter(email=email).first()
    if user is None:
        user = User(username=email, email=email)
        user.set_unusable_password()  # the invited person sets their own password
        user.save()
    elif Membership.objects.filter(user=user, organization=organization).exists():
        raise DomainError("This person is already a member of this organization.")

    invited = _restore_or_create_membership(user, organization, role, crm_access)

    clients = Client.objects.filter(organization=organization, archived_at__isnull=True, pk__in=client_ids)
    for client in clients:
        _restore_or_create_access(organization, client, invited)

    record_event(
        organization=organization,
        actor=membership.user,
        action=MEMBER_INVITED,
        entity=invited,
        metadata={"role": role, "crm_access": bool(crm_access), "clients": sorted(str(c.pk) for c in clients)},
    )
    # The email is sent by the view right after this, so a failure reaches the owner (D-125).
    return invited


@transaction.atomic
def remove_member(membership, target):
    """Remove a person's access to the organization. Their account and history stay."""
    require_capability(membership, Capability.MANAGE_TEAM)
    organization = membership.organization
    if target.organization_id != organization.pk:
        raise DomainError("This membership belongs to another organization.")
    if target.user_id == membership.user_id:
        raise DomainError("You cannot remove your own access.")
    if target.role == Role.OWNER.value and _owner_count(organization) <= 1:
        raise DomainError("The last owner of the organization cannot be removed.")

    record_event(
        organization=organization,
        actor=membership.user,
        action=MEMBER_REMOVED,
        entity=target,
        metadata={"email": target.user.email, "role": target.role},
    )
    ClientAccess.objects.filter(membership=target).delete()
    target.delete()
    # The person's open browsers stop working at once (AUTH-012). Their account stays.
    end_user_sessions(target.user)


@transaction.atomic
def restore_member(membership, target):
    """Give a removed person their access back (D-124): same role and the same clients.

    Only while the person's data is not anonymized. Clients archived since the removal stay hidden.
    """
    require_capability(membership, Capability.MANAGE_TEAM)
    organization = membership.organization
    if target.organization_id != organization.pk:
        raise DomainError("This membership belongs to another organization.")
    if target.deleted_at is None:
        raise DomainError("This person already has access to the organization.")
    if target.user.email.endswith("@" + ANONYMOUS_DOMAIN):
        raise DomainError("Anonymized data cannot be restored. Invite the person again instead.")

    target.deleted_at = None
    target.save(update_fields=["deleted_at"])
    ClientAccess.all_objects.filter(
        membership=target, deleted_at__isnull=False, client__archived_at__isnull=True
    ).update(deleted_at=None)
    record_event(
        organization=organization,
        actor=membership.user,
        action=MEMBER_RESTORED,
        entity=target,
        metadata={"role": target.role},
    )
    return target


def _restore_or_create_membership(user, organization, role, crm_access=False):
    """A removed person who is invited again gets their old membership back (soft delete, DAT-007).

    The unique (user, organization) constraint allows one row, so the removed row is reused.
    """
    former = Membership.all_objects.filter(user=user, organization=organization).first()
    if former is None:
        return Membership.objects.create(
            user=user, organization=organization, role=role, crm_access=crm_access
        )
    former.role = role
    former.crm_access = crm_access
    former.deleted_at = None
    former.save(update_fields=["role", "crm_access", "deleted_at"])
    return former


@transaction.atomic
def set_crm_access(membership, target, *, allowed):
    """Owner grants or removes CRM access for one person (D-16, answer 4B)."""
    require_capability(membership, Capability.MANAGE_TEAM)
    if target.organization_id != membership.organization_id:
        raise DomainError("This membership belongs to another organization.")
    if target.deleted_at is not None:
        raise DomainError("This person has no access to the organization.")
    if target.crm_access == allowed:
        return target
    previous = target.crm_access
    target.crm_access = allowed
    target.save(update_fields=["crm_access"])
    # PRM-010: the audit keeps before and after.
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=MEMBER_CRM_ACCESS_CHANGED,
        entity=target,
        metadata={"crm_access_from": previous, "crm_access_to": allowed},
    )
    return target


@transaction.atomic
def update_member(membership, target, *, role, client_ids=(), crm_access=False):
    """Owner edits one person: role, CRM access and which clients they can see (AUTH-024, CLI-004).

    Owners see every client, so their client list is left alone. Clients that are archived
    are not changed here (they are hidden, not removed). Every change is audited.
    """
    require_capability(membership, Capability.MANAGE_TEAM)
    organization = membership.organization
    if target.organization_id != organization.pk:
        raise DomainError("This membership belongs to another organization.")
    if target.deleted_at is not None:
        raise DomainError("This person has no access to the organization.")
    if target.user_id == membership.user_id and role != target.role:
        raise DomainError("You cannot change your own role.")
    if target.role == Role.OWNER.value and role != Role.OWNER.value and _owner_count(organization) <= 1:
        raise DomainError("The last owner of the organization cannot be changed.")

    previous = {"role": target.role, "crm_access": target.crm_access}
    target.role = role
    target.crm_access = bool(crm_access)
    target.save(update_fields=["role", "crm_access"])

    added, removed = [], []
    if role != Role.OWNER.value:
        wanted = set(
            Client.objects.filter(
                organization=organization, archived_at__isnull=True, pk__in=client_ids
            ).values_list("pk", flat=True)
        )
        active = Client.objects.filter(organization=organization, archived_at__isnull=True)
        for client in active:
            has_access = ClientAccess.objects.filter(client=client, membership=target).exists()
            if client.pk in wanted and not has_access:
                _restore_or_create_access(organization, client, target)
                added.append(str(client.pk))
            elif client.pk not in wanted and has_access:
                ClientAccess.objects.filter(client=client, membership=target).delete()
                removed.append(str(client.pk))

    record_event(
        organization=organization,
        actor=membership.user,
        action=MEMBER_UPDATED,
        entity=target,
        metadata={
            "role_from": previous["role"],
            "role_to": target.role,
            "crm_access_from": previous["crm_access"],
            "crm_access_to": target.crm_access,
            "clients_added": sorted(added),
            "clients_removed": sorted(removed),
        },
    )
    return target


def _restore_or_create_access(organization, client, membership):
    access = ClientAccess.all_objects.filter(client=client, membership=membership).first()
    if access is None:
        ClientAccess.objects.create(organization=organization, client=client, membership=membership)
    elif access.deleted_at is not None:
        access.deleted_at = None
        access.save(update_fields=["deleted_at"])


@transaction.atomic
def anonymize_member(membership, target):
    """Replace a removed person's personal data with an anonymous marker (DAT-011, D-17).

    The records stay: their comments, approvals and audit events keep pointing at the same
    account, which no longer shows a name or an email. Only a person whose access was removed
    can be anonymized, so an active person's data is never changed by mistake.
    """
    require_capability(membership, Capability.MANAGE_TEAM)
    organization = membership.organization
    if target.organization_id != organization.pk:
        raise DomainError("This membership belongs to another organization.")
    if target.deleted_at is None:
        raise DomainError("Remove this person's access before anonymizing their data.")
    user = target.user
    if user.email.endswith("@" + ANONYMOUS_DOMAIN):
        return target  # already anonymized
    # One account serves every company the person belongs to. While another company still has them on its team,
    # this one cannot switch the account off (SEC-002).
    if Membership.objects.filter(user=user).exists():
        raise DomainError("This account is still in use, so it cannot be anonymized. Contact support.")

    old_address = user.email
    marker = f"anonymous-{uuid.uuid4().hex[:12]}"
    user.email = f"{marker}@{ANONYMOUS_DOMAIN}"
    user.username = marker
    user.first_name = ""
    user.last_name = ""
    user.timezone = ""
    user.is_active = False
    user.set_unusable_password()
    user.save()
    forget_person(user, old_address)
    # The profile is personal data as well (docs/data-types.md, rows 20, 21 and 23).
    Membership.all_objects.filter(user=user).update(
        phone="", birthday_day=None, birthday_month=None, job_title="", responsibilities="", notes=""
    )
    # The authenticator stays encrypted, but it is switched off so it can never be used.
    MFADevice.objects.filter(user=user).update(confirmed=False)

    record_event(
        organization=organization,
        actor=membership.user,
        action=MEMBER_ANONYMIZED,
        entity=target,
        metadata={"role": target.role},
    )
    return target


def _owner_count(organization):
    return Membership.objects.filter(organization=organization, role=Role.OWNER.value).count()


def send_invitation_email(user, organization):
    """Email the activation link (7 days, G-26). A failed send is recorded; the invitation stays valid."""
    activation.send_activation_email(user, organization)


def resend_activation(membership, target):
    """Owner action: a new activation link for a person who has not set their password yet (AUTH-034).

    Records the action. The view sends the email with send_invitation, so a failure reaches the owner.
    """
    require_capability(membership, Capability.MANAGE_TEAM)
    user = target.user
    if not activation.is_waiting(user):
        raise DomainError("This person has already set a password.")
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=ACTIVATION_RESENT,
        entity=target,
        metadata={},
    )


def send_invitation(membership, target):
    """Email the activation link now. Returns False when the email could not be sent (D-125)."""
    require_capability(membership, Capability.MANAGE_TEAM)
    return activation.send_activation_email(target.user, membership.organization)


@transaction.atomic
def create_organization(platform_user, *, name, timezone_name, owner_name, owner_email):
    """A platform administrator creates a company and names its first owner by email (D-47, option A).

    The administrator is not made a member, so they cannot see the company's data afterwards
    (SEC-010, SEC-017). The owner receives the invitation to set a password. Any existing account
    with that email is added as the owner, the same as an invitation (AUTH-013).
    """
    if not platform_user.is_superuser:
        raise PermissionDenied
    email = owner_email.strip().lower()
    organization = Organization.objects.create(name=name.strip(), timezone=timezone_name)

    user = User.objects.filter(email=email).first()
    if user is None:
        user = User(username=email, email=email, first_name=owner_name.strip())
        user.set_unusable_password()  # the owner sets their own password from the invitation link
        user.save()
    Membership.objects.create(user=user, organization=organization, role=Role.OWNER.value)

    record_event(
        organization=organization,
        actor=platform_user,
        action=ORGANIZATION_CREATED,
        entity=organization,
        metadata={"timezone": timezone_name},
    )
    transaction.on_commit(lambda: send_invitation_email(user, organization))
    return organization
