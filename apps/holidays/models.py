"""Holiday calendar, country-agnostic (CAL-041 to CAL-044; D-156).

One row is one national holiday of one country on one date. No country is special here: the rules that use the
calendar (business days in finance) name the country they need. Rows come from an import (import_holidays), never
from a web request.
"""

from django.db import models

from apps.core.models import UUIDModel


class Holiday(UUIDModel):
    country = models.CharField(max_length=2, help_text="ISO 3166-1 alpha-2, for example BR.")
    date = models.DateField()
    name = models.CharField(max_length=200)
    # Where the row came from, for example "csv:holidays-2027.csv" or "openholidays:holidays.public.csv".
    source = models.CharField(max_length=160)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "holidays_holiday"
        ordering = ["country", "date", "name"]
        constraints = [
            models.UniqueConstraint(fields=["country", "date", "name"], name="uniq_holiday_country_date_name"),
        ]

    def __str__(self):
        return f"{self.country} {self.date:%Y-%m-%d} {self.name}"
