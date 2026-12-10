"""The platform administrator's company view (D-49, answered by Igor Lisboa 2026-12-10).

A platform administrator (superuser) can open any company and see and do everything there,
at owner level. They are not a member of the company: no membership row is created, so the
team list, notifications and member counts are unchanged. Instead the web edge builds a
temporary, unsaved membership for the chosen company (`admin_membership`). Every capability
check and every query still runs on the backend with that membership (SEC-017).

Opening and leaving a company are audited (SEC-010), with the administrator as the actor.
Only one company is open at a time; the choice lasts for the session.
"""

from django.core.exceptions import PermissionDenied

from apps.core.audit import record_event

from .models import Membership, Organization
from .roles import Role

ADMIN_ORGANIZATION_SESSION_KEY = "admin_organization_id"
ORGANIZATION_VIEW_OPENED = "organization.admin_view_opened"
ORGANIZATION_VIEW_CLOSED = "organization.admin_view_closed"


def is_platform_admin(user):
    return bool(user and user.is_authenticated and user.is_superuser)


def is_saved_membership(membership):
    """False for the temporary platform-administrator membership, which is never written to the database."""
    return not membership._state.adding


def admin_membership(user, organization):
    """A temporary owner-level membership for the platform administrator. It is never saved."""
    membership = Membership(user=user, organization=organization, role=Role.OWNER.value)
    membership.platform_view = True  # read by the templates to show the banner
    return membership


def open_company(user, organization_id):
    """Open a company for the administrator. Only platform administrators; the company must exist."""
    if not is_platform_admin(user):
        raise PermissionDenied
    organization = Organization.objects.filter(pk=organization_id).first()
    if organization is None:
        return None
    record_event(
        organization=organization,
        actor=user,
        action=ORGANIZATION_VIEW_OPENED,
        entity=organization,
        metadata={},
    )
    return organization


def close_company(user, organization):
    """Record that the administrator left the company view."""
    if not is_platform_admin(user):
        raise PermissionDenied
    record_event(
        organization=organization,
        actor=user,
        action=ORGANIZATION_VIEW_CLOSED,
        entity=organization,
        metadata={},
    )


def open_company_id(request):
    """The company the administrator has open in this session, or None."""
    if not is_platform_admin(request.user):
        return None
    return request.session.get(ADMIN_ORGANIZATION_SESSION_KEY) or None
