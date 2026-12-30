from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone, translation

from .admin_view import admin_membership, open_company_id
from .models import Membership, MFADevice, Organization, User

ACTIVE_MEMBERSHIP_SESSION_KEY = "active_membership_id"


def get_active_membership(request):
    """Return the membership the user is working in.

    A user with several organizations picks one; we remember the choice in the
    session. Without a valid choice we use their first membership.
    """
    # A platform administrator with a company open sees it at owner level (D-49, SEC-010).
    open_id = open_company_id(request)
    if open_id:
        organization = Organization.objects.filter(pk=open_id).first()
        if organization is not None:
            return admin_membership(request.user, organization)

    memberships = list(Membership.objects.select_related("organization").filter(user=request.user))
    if not memberships:
        return None

    # The session stores the id as text (JSON), so compare as text.
    chosen_id = str(request.session.get(ACTIVE_MEMBERSHIP_SESSION_KEY, ""))
    for membership in memberships:
        if str(membership.id) == chosen_id:
            return membership
    return memberships[0]


def viewer_zone_name(user, membership):
    """The time zone a person sees: their own when set (AUTH-045), otherwise the company's (AUTH-046)."""
    if user is not None and getattr(user, "is_authenticated", False) and user.timezone:
        return user.timezone
    return membership.organization.timezone


class OrganizationTimezoneMiddleware:
    """Show and enter dates in the viewer's time zone (D-89, AUTH-046).

    The person's own zone is used when they set one, otherwise the active organization's.
    Times are stored in UTC; this only changes how they are displayed and typed.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        membership = getattr(request, "membership", None)
        if membership is None:
            timezone.deactivate()
        else:
            try:
                timezone.activate(ZoneInfo(viewer_zone_name(getattr(request, "user", None), membership)))
            except (ZoneInfoNotFoundError, ValueError):
                timezone.activate(ZoneInfo("UTC"))
        return self.get_response(request)


class PersonLanguageMiddleware:
    """The language of a signed-in person (NFR-005).

    Somebody who never chose gets the language of their device (Django's LocaleMiddleware reads it, English when it is
    not one of ours). From then on it is theirs: their emails use it, and so does any other device they sign in on.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        chosen_here = request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME)
        if not user.is_authenticated or (chosen_here and user.language):
            return self.get_response(request)
        if user.language:
            translation.activate(user.language)
            request.LANGUAGE_CODE = user.language
        elif chosen_here or request.headers.get("Accept-Language"):
            User.objects.filter(pk=user.pk, language="").update(language=translation.get_language())
        return self.get_response(request)


class ActiveMembershipMiddleware:
    """Sets request.membership (or None) for every request."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.membership = None
        if request.user.is_authenticated:
            request.membership = get_active_membership(request)
        return self.get_response(request)


MFA_SESSION_KEY = "mfa_verified"
MFA_EXEMPT_PREFIXES = ("/accounts/mfa/", "/accounts/logout/", "/i18n/", "/static/")


class MFAEnforcementMiddleware:
    """After the password, people with two-step sign-in on must enter a code once per session."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if (
            user is not None
            and user.is_authenticated
            and not request.session.get(MFA_SESSION_KEY)
            and not request.path.startswith(MFA_EXEMPT_PREFIXES)
        ):
            if MFADevice.objects.filter(user=user, confirmed=True).exists():
                return redirect(f"{reverse('mfa_verify')}?next={request.get_full_path()}")
        return self.get_response(request)


class IdleTimeoutMiddleware:
    """Sign people out after a period without activity (TD-S8, answer 6A).

    The length comes from settings.SESSION_IDLE_TIMEOUT_SECONDS. The 8-hour default is a
    PROPOSAL (not yet confirmed by the product owner). Ending the session uses Django's
    logout, so the session row is removed as well.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            now = timezone.now().timestamp()
            last = request.session.get("last_activity")
            limit = getattr(settings, "SESSION_IDLE_TIMEOUT_SECONDS", 8 * 3600)
            if last is not None and now - last > limit:
                from django.contrib.auth import logout

                logout(request)
                return redirect(f"{reverse('login')}?timeout=1")
            request.session["last_activity"] = now
        return self.get_response(request)
