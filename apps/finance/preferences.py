"""The business-day country and the currencies of a company (Igor, 2026-12-28: held on the organization).

They are set on the organization settings page (apps/accounts/company_settings.py). This module only reads them
for the finance pages and for repeats, and lists the countries for the form.
"""

from apps.core.countries import COUNTRIES


def country_choices():
    """(code, name) pairs for the country list. The names are lazy translations (apps/core/countries.py)."""
    return [(code, name) for code, _calling, name in COUNTRIES]


def business_day_countries(organization):
    return list(organization.business_day_countries or [])
