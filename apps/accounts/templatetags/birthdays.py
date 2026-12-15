"""Template tags for the birthday marker (AUTH-044)."""

from django import template
from django.utils import timezone
from django.utils.html import format_html
from django.utils.translation import gettext

from apps.accounts.models import Membership
from apps.accounts.profile import can_see_birthdays, is_birthday

register = template.Library()


@register.simple_tag(takes_context=True)
def birthday_marker(context, member):
    """A cake after the name when today is this person's birthday and the viewer may see birthdays.

    Client people never see team birthdays (AUTH-039, AUTH-044): the viewer must be a team role.
    """
    viewer = context.get("request").membership if context.get("request") else None
    if not can_see_birthdays(viewer) or not is_birthday(member, timezone.localdate()):
        return ""
    label = gettext("Birthday today")
    return format_html(' <span class="birthday-marker" role="img" aria-label="{}" title="{}">🎂</span>', label, label)


@register.simple_tag(takes_context=True)
def user_birthday_marker(context, user):
    """The same 🎂 for a person shown by login (task owner, board assignee), in the viewer's company."""
    request = context.get("request")
    viewer = request.membership if request else None
    if user is None or viewer is None or not can_see_birthdays(viewer):
        return ""
    membership = Membership.objects.filter(user=user, organization=viewer.organization).first()
    if membership is None or not is_birthday(membership, timezone.localdate()):
        return ""
    label = gettext("Birthday today")
    return format_html(' <span class="birthday-marker" role="img" aria-label="{}" title="{}">🎂</span>', label, label)
