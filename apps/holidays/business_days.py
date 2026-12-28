"""Business days for the company's countries (D-156 answer C; CAL-043, CAL-044; Igor, 2026-12-28).

A business day is Monday to Friday that is not a holiday of any of the countries named. With no country named,
every Monday to Friday is a business day (Igor: leave it empty to skip the holiday question). A country with no
imported holidays for the year is refused, because the answer would silently count its holidays as working days.
A single country code is accepted too, for the older callers.
"""

import calendar
from datetime import date

from apps.core.exceptions import DomainError

from .models import Holiday


def _codes(countries):
    if not countries:
        return []
    if isinstance(countries, str):
        countries = [countries]
    return sorted({code for code in countries if code})


def has_holidays(country, year):
    return Holiday.objects.filter(country=country, date__year=year).exists()


def is_business_day(countries, day):
    if day.weekday() >= 5:
        return False
    codes = _codes(countries)
    if not codes:
        return True
    return not Holiday.objects.filter(country__in=codes, date=day).exists()


def nth_business_day(countries, year, month, n):
    """The n-th business day of the month (1 is the first). A day past the month's last business day falls on it.

    With several countries, a day is a holiday when any of them has it. Raises DomainError when a named country has
    no holidays imported for that year, or when n is below 1.
    """
    if n < 1:
        raise DomainError("Enter a business day between 1 and 23.")
    codes = _codes(countries)
    for code in codes:
        if not has_holidays(code, year):
            raise DomainError("No holidays are imported for this country and year.")
    holidays = set(
        Holiday.objects.filter(country__in=codes, date__year=year, date__month=month).values_list("date", flat=True)
    )
    last = calendar.monthrange(year, month)[1]
    days = [
        date(year, month, number)
        for number in range(1, last + 1)
        if date(year, month, number).weekday() < 5 and date(year, month, number) not in holidays
    ]
    return days[min(n, len(days)) - 1]
