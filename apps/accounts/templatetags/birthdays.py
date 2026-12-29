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
    # Read once per page: the board shows this tag once for each person on each card.
    if not hasattr(request, "_birthday_user_ids"):
        today = timezone.localdate()
        members = Membership.objects.filter(organization=viewer.organization, birthday_day__isnull=False)
        request._birthday_user_ids = {member.user_id for member in members if is_birthday(member, today)}
    if user.pk not in request._birthday_user_ids:
        return ""
    label = gettext("Birthday today")
    return format_html(' <span class="birthday-marker" role="img" aria-label="{}" title="{}">🎂</span>', label, label)
