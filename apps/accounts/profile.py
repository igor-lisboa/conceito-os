"""Profile rules for people: job title list, birthday, and who sees a birthday (D-76, D-86, G-24, AUTH-037 to AUTH-044).

Birthdays are stored as day and month, with no year (G-24), so the only personal value is the day.
"""

import calendar
from datetime import date

from django.utils.translation import gettext_lazy as _

from .roles import Role

# AUTH-037: the job title is picked from this list, plus "Other" (typed). Labels are English; pt-BR is in the catalog.
JOB_TITLE_CHOICES = [
    ("director", _("Director")),
    ("operations_head", _("Operations head")),
    ("content_head", _("Content head")),
    ("customer_service", _("Customer service")),
    ("customer_service_assistant", _("Customer service assistant")),
    ("social_media", _("Social media")),
    ("content_planning", _("Content planning")),
    ("designer", _("Designer")),
    ("videomaker", _("Videomaker")),
    ("video_editor", _("Video editor")),
    ("photographer", _("Photographer")),
    ("audiovisual_producer", _("Audiovisual producer")),
    ("other", _("Other")),
]
JOB_TITLE_VALUES = {value for value, _label in JOB_TITLE_CHOICES}


def validate_birthday(day, month):
    """Return an error key when the day and month do not form a real date, else None.

    29 February is accepted: the year is not stored, so a birthday in a leap year must stay valid.
    """
    if day is None and month is None:
        return None
    if day is None or month is None:
        return "incomplete"
    try:
        date(2000, month, day)  # 2000 is a leap year, so 29 February is a real day
    except ValueError:
        return "invalid"
    return None


def is_birthday(membership, today):
    """True when today (a date in the viewer's time zone) is this membership's birthday."""
    if membership.birthday_day is None or membership.birthday_month is None:
        return False
    if (membership.birthday_month, membership.birthday_day) == (today.month, today.day):
        return True
    # On 1 March in a common year, a 29 February birthday is celebrated (no year is stored).
    if (membership.birthday_month, membership.birthday_day) == (2, 29) and not calendar.isleap(today.year):
        return today.month == 3 and today.day == 1
    return False


def can_see_birthdays(viewer):
    """Team roles see birthdays; end clients never do (AUTH-039: client people never see team birthdays)."""
    return viewer is not None and viewer.role != Role.CLIENT
