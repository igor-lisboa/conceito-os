"""The company's finance settings: its currencies and the countries of its business days (Igor, 2026-12-28).

They are held on the organization and set on the organization settings page. Owner only (MANAGE_FINANCE).
At least one currency is required; several are allowed. No country is allowed too: the business-day rules then
count Monday to Friday only. Every change is audited with the old and the new value.
"""

from django.db import transaction

from apps.core.audit import record_event
from apps.core.currency import Currency
from apps.core.exceptions import DomainError
from apps.holidays.providers import COUNTRY_CODES

from .permissions import Capability, require_capability

FINANCE_SETTINGS_CHANGED = "organization.finance_settings_changed"


def _unique(values):
    seen = []
    for value in values:
        code = (value or "").strip().upper()
        if code and code not in seen:
            seen.append(code)
    return seen


@transaction.atomic
def save_finance_settings(membership, currencies, business_day_countries):
    require_capability(membership, Capability.MANAGE_FINANCE)
    codes = _unique(currencies)
    if not codes:
        raise DomainError("Choose at least one currency.")
    if any(code not in Currency.values() for code in codes):
        raise DomainError("Unknown currency.")
    countries = _unique(business_day_countries)
    if any(code not in COUNTRY_CODES for code in countries):
        raise DomainError("Unknown country code.")

    organization = membership.organization
    new = {"currencies": codes, "business_day_countries": countries}
    changes = {
        field: {"from": getattr(organization, field), "to": value}
        for field, value in new.items()
        if list(getattr(organization, field) or []) != value
    }
    if not changes:
        return organization
    for field, value in new.items():
        setattr(organization, field, value)
    organization.save(update_fields=list(new))
    record_event(
        organization=organization,
        actor=membership.user,
        action=FINANCE_SETTINGS_CHANGED,
        entity=organization,
        metadata={"changes": changes},
    )
    return organization
