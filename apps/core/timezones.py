"""The time zones offered for companies and people (D-89, G-40, G-41, AUTH-047).

The list is built from the IANA database that Python ships (zoneinfo). Brazil's zones come
first with their friendly names; every other zone in the region folders is listed with its
current UTC offset and city, sorted by label. Labels are translated when the list is read,
so each request gets the language it was asked in.
"""

from datetime import datetime
from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

from django.utils.translation import gettext
from django.utils.translation import gettext_noop as _

# Brazil first, in the order the settings screen always used.
BRAZIL_FIRST = [
    ("America/Sao_Paulo", _("São Paulo, Rio, Belo Horizonte (Brasília)")),
    ("America/Manaus", _("Manaus")),
    ("America/Cuiaba", _("Cuiabá")),
    ("America/Fortaleza", _("Fortaleza, Salvador, Recife")),
    ("America/Belem", _("Belém")),
    ("America/Rio_Branco", _("Rio Branco")),
    ("America/Noronha", _("Fernando de Noronha")),
]

# The IANA region folders. Etc/* (GMT+3 style names) and legacy top-level names such as US/Pacific are left out.
REGIONS = ("Africa", "America", "Antarctica", "Asia", "Atlantic", "Australia", "Europe", "Indian", "Pacific")


def _offset_label(name, now):
    total = int(now.astimezone(ZoneInfo(name)).utcoffset().total_seconds() // 60)
    sign = "+" if total >= 0 else "−"
    hours, minutes = divmod(abs(total), 60)
    return f"UTC{sign}{hours:02d}:{minutes:02d}"


def _city(name):
    return name.split("/")[-1].replace("_", " ")


@lru_cache(maxsize=1)
def _zones():
    """(name, offset, city) for every zone, in a fixed order. Translation-free, so it can be cached."""
    now = datetime.now(ZoneInfo("UTC"))
    brazil = {name for name, _label in BRAZIL_FIRST}
    others = []
    for name in available_timezones():
        if name.split("/")[0] in REGIONS and name not in brazil:
            others.append((name, _offset_label(name, now), _city(name)))
    others.sort(key=lambda zone: (zone[1], zone[2], zone[0]))
    brazil_zones = [(name, _offset_label(name, now), None) for name, _label in BRAZIL_FIRST]
    return brazil_zones + others + [("UTC", "UTC+00:00", "UTC")]


def zone_choices():
    """Return [(iana_name, label)] for a choice field. Labels are translated at call time."""
    friendly = dict(BRAZIL_FIRST)
    choices = []
    for name, offset, city in _zones():
        label = gettext(friendly[name]) if name in friendly else city
        choices.append((name, f"({offset}) {label}"))
    return choices


def is_known_zone(name):
    return any(zone_name == name for zone_name, _offset, _city in _zones())


def company_zone(organization):
    """The company's time zone, UTC when the stored name is unknown."""
    try:
        return ZoneInfo(organization.timezone)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def company_today(organization):
    """Today's date in the company's time zone. Date-only rules use it (G-40, AUTH-046).

    A person's own zone changes how times look, never whether a task is due today or overdue.
    """
    from django.utils import timezone

    return timezone.now().astimezone(company_zone(organization)).date()
