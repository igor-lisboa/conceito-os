"""Finance settings of an organization: the country whose holidays set the business days (D-156, CAL-043).

Owner only (MANAGE_FINANCE). A blank country is allowed and means no business-day repeat (CAL-043). The country is
never assumed: it must be an ISO code from apps/core/countries.py.
"""

from django.db import transaction

from apps.accounts.permissions import Capability, require_capability
from apps.core.audit import record_event
from apps.core.countries import COUNTRIES
from apps.core.exceptions import DomainError
from apps.holidays.providers import COUNTRY_CODES

from .models import FinanceSettings

SETTINGS_CHANGED = "finance.settings_changed"


def settings_for(organization):
    """The organization's settings, or the defaults when none were saved yet (nothing is written by a read)."""
    row = FinanceSettings.objects.filter(organization=organization).first()
    return row if row is not None else FinanceSettings(organization=organization)


def business_day_country(organization):
    return settings_for(organization).business_day_country


def country_choices():
    """(code, name) pairs for the settings form. The names are lazy translations (apps/core/countries.py)."""
    return [(code, name) for code, _calling, name in COUNTRIES]


@transaction.atomic
def save_business_day_country(membership, code):
    require_capability(membership, Capability.MANAGE_FINANCE)
    code = (code or "").strip().upper()
    if code and code not in COUNTRY_CODES:
        raise DomainError("Unknown country code.")
    row, _created = FinanceSettings.objects.get_or_create(organization=membership.organization)
    previous = row.business_day_country
    row.business_day_country = code
    row.save(update_fields=["business_day_country", "updated_at"])
    record_event(
        organization=membership.organization,
        actor=membership.user,
        action=SETTINGS_CHANGED,
        entity=row,
        metadata={"field": "business_day_country", "from": previous, "to": code},
    )
    return row
