from django.conf import settings
from django.utils import timezone

from apps.accounts.roles import Role

from .models import Membership
from .profile import is_birthday


def organization_switcher(request):
    """The organizations this person belongs to, for the top-bar switcher (AUTH-013).

    Empty unless the person belongs to more than one, so the switcher only appears when needed.
    """
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"switchable_memberships": []}
    memberships = list(Membership.objects.select_related("organization").filter(user=user))
    return {"switchable_memberships": memberships if len(memberships) > 1 else []}


def birthday_celebration(request):
    """Tells the page whether it is the viewer's birthday today, in the viewer's time zone (AUTH-043).

    The celebration is for the person themselves; others only see the 🎂 marker (AUTH-044).
    """
    membership = getattr(request, "membership", None)
    user = getattr(request, "user", None)
    if membership is None or user is None or not user.is_authenticated:
        return {"birthday_today": False, "birthday_key": ""}
    today = timezone.localdate()
    if not is_birthday(membership, today):
        return {"birthday_today": False, "birthday_key": ""}
    return {"birthday_today": True, "birthday_key": today.isoformat()}


def viewer_time_zone(request):
    """Names the viewer's time zone next to times when it differs from the company's (AUTH-046).

    Empty when the viewer uses the company's zone, so nothing is named unless it is needed.
    """
    from .middleware import viewer_zone_name

    membership = getattr(request, "membership", None)
    user = getattr(request, "user", None)
    if membership is None or user is None or not user.is_authenticated:
        return {"viewer_zone_note": ""}
    viewer = viewer_zone_name(user, membership)
    company = membership.organization.timezone
    return {"viewer_zone_note": "" if viewer == company else viewer}


def support_whatsapp(request):
    """The WhatsApp support link, for team users only (D-66, AUTH-042). Hidden when the number is not set."""
    import re

    from django.conf import settings

    membership = getattr(request, "membership", None)
    digits = re.sub(r"\D", "", getattr(settings, "SUPPORT_WHATSAPP_NUMBER", "") or "")
    if membership is None or membership.role == Role.CLIENT or not digits:
        return {"support_whatsapp_url": ""}
    return {"support_whatsapp_url": f"https://wa.me/{digits}"}


def realtime_polling(request):
    """The refresh interval for the chats, in seconds; 0 means no polling (DLV-046, G-12)."""
    return {"realtime_poll_seconds": settings.REALTIME_POLL_SECONDS}
