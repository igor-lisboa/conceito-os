"""Business days for a country (D-156 answer C; CAL-043, CAL-044).

A business day is Monday to Friday that is not a holiday of the country in the calendar. The rules never assume a
country: the caller names it. A year with no imported holidays for the country is refused, because the answer
would silently count its holidays as working days.
"""

import calendar
from datetime import date

from apps.core.exceptions import DomainError

from .models import Holiday


def has_holidays(country, year):
    return Holiday.objects.filter(country=country, date__year=year).exists()


def is_business_day(country, day):
    if day.weekday() >= 5:
        return False
    return not Holiday.objects.filter(country=country, date=day).exists()


def nth_business_day(country, year, month, n):
    """The n-th business day of the month (1 is the first). A day past the month's last business day falls on it.

    Raises DomainError when the country is blank (no business-day rule without a country, CAL-043) or when the
    calendar has no holidays for that country and year.
    """
    if not country:
        raise DomainError("Choose the country for business days in the finance settings.")
    if n < 1:
        raise DomainError("Enter a business day between 1 and 23.")
    if not has_holidays(country, year):
        raise DomainError("No holidays are imported for this country and year.")
    holidays = set(
        Holiday.objects.filter(country=country, date__year=year, date__month=month).values_list("date", flat=True)
    )
    last = calendar.monthrange(year, month)[1]
    days = [
        date(year, month, number)
        for number in range(1, last + 1)
        if date(year, month, number).weekday() < 5 and date(year, month, number) not in holidays
    ]
    return days[min(n, len(days)) - 1]
