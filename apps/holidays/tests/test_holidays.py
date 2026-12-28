"""Holiday calendar: providers, the import command and business days (CAL-041 to CAL-044; D-156 answer C)."""

import tempfile
from datetime import date
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from apps.core.exceptions import DomainError
from apps.holidays import providers
from apps.holidays.business_days import is_business_day, nth_business_day
from apps.holidays.models import Holiday

OPENHOLIDAYS_SAMPLE = (
    "Id;Country;StartDate;EndDate;Type;RegionalScope;TemporalScope;Name\n"
    "a1;BR;2027-01-01;;Public;National;;PT Confraternização Universal,EN New Year's Day,DE Neujahrstag\n"
    "a2;BR;2027-02-16;2027-02-17;Optional;National;;PT Carnaval,EN Carnival,DE Karneval\n"
    "a3;BR;2027-04-21;;Public;National;;PT Dia de Tiradentes\n"
    "a4;BR;2027-04-21;;Public;Regional;;PT Dia regional,EN Regional day\n"
    "a5;FR;2027-05-01;;Public;National;;PT Fête du Travail,EN Labour Day\n"
    "a6;BR;2027-12-25;;Public;National;;PT Natal,EN Christmas,DE Weihnachten\n"
)


def write_temp(name, text):
    directory = tempfile.mkdtemp()
    path = Path(directory) / name
    path.write_text(text, encoding="utf-8")
    return path


class OpenHolidaysProviderTests(TestCase):
    def test_keeps_public_national_holidays_of_the_country_and_reads_english_names(self):
        path = write_temp("holidays.public.csv", OPENHOLIDAYS_SAMPLE)
        records = providers.read_openholidays(path, "BR")
        names = {(r.date, r.name) for r in records}
        self.assertIn((date(2027, 1, 1), "New Year's Day"), names)
        self.assertIn((date(2027, 4, 21), "Dia de Tiradentes"), names)  # no EN name: the first one
        self.assertIn((date(2027, 12, 25), "Christmas"), names)
        # Optional (Carnaval), regional and other countries are not imported (CAL-042).
        self.assertNotIn("Carnival", {r.name for r in records})
        self.assertNotIn("Dia regional", {r.name for r in records})
        self.assertNotIn("Labour Day", {r.name for r in records})
        self.assertTrue(all(r.source == "openholidays:holidays.public.csv" for r in records))

    def test_a_file_without_the_country_or_the_columns_is_refused(self):
        path = write_temp("holidays.public.csv", OPENHOLIDAYS_SAMPLE)
        with self.assertRaisesMessage(DomainError, "No public national holidays for this country in the file."):
            providers.read_openholidays(path, "DE")
        other = write_temp("other.csv", "a,b\n1,2\n")
        with self.assertRaisesMessage(DomainError, "The file is not an OpenHolidays holidays file."):
            providers.read_openholidays(other, "BR")


class CsvProviderTests(TestCase):
    def test_reads_date_and_name_columns(self):
        path = write_temp("feriados.csv", "date,name,note\n2027-09-07,Independência,x\n")
        records = providers.read_csv(path, "br")
        self.assertEqual(len(records), 1)
        self.assertEqual(
            (records[0].country, records[0].date, records[0].name), ("BR", date(2027, 9, 7), "Independência"),
        )
        self.assertEqual(records[0].source, "csv:feriados.csv")

    def test_missing_columns_bad_dates_and_unknown_countries_are_refused(self):
        with self.assertRaisesMessage(DomainError, "The CSV file needs the columns date and name."):
            providers.read_csv(write_temp("a.csv", "day,title\n2027-01-01,x\n"), "BR")
        with self.assertRaisesMessage(DomainError, "A date in the CSV file is not YYYY-MM-DD."):
            providers.read_csv(write_temp("b.csv", "date,name\n01/01/2027,x\n"), "BR")
        with self.assertRaisesMessage(DomainError, "Unknown country code."):
            providers.read_csv(write_temp("c.csv", "date,name\n2027-01-01,x\n"), "XX")


class ImportCommandTests(TestCase):
    def run_import(self, *args):
        out = StringIO()
        call_command("import_holidays", *args, stdout=out)
        return out.getvalue()

    def test_the_import_is_idempotent(self):
        path = write_temp("holidays.public.csv", OPENHOLIDAYS_SAMPLE)
        first = self.run_import("--source", "openholidays", "--country", "BR", "--file", str(path))
        self.assertIn("3 new", first)
        self.assertEqual(Holiday.objects.filter(country="BR").count(), 3)
        second = self.run_import("--source", "openholidays", "--country", "BR", "--file", str(path))
        self.assertIn("0 new", second)
        self.assertEqual(Holiday.objects.filter(country="BR").count(), 3)

    def test_a_csv_import_stores_its_source_label(self):
        path = write_temp("2027.csv", "date,name\n2027-10-12,Nossa Senhora\n")
        self.run_import("--source", "csv", "--country", "BR", "--file", str(path))
        holiday = Holiday.objects.get(country="BR", date=date(2027, 10, 12))
        self.assertEqual(holiday.source, "csv:2027.csv")

    def test_a_missing_file_is_a_command_error(self):
        with self.assertRaises(CommandError):
            self.run_import("--source", "csv", "--country", "BR", "--file", "does-not-exist.csv")


class BusinessDayTests(TestCase):
    """CAL-043: Monday to Friday, not a holiday of the country. CAL-044: the n-th one of a month."""

    def setUp(self):
        # January 2027: 1st is a Friday (holiday). Business days: 4 to 8, 11 to 15, 18 to 22, 25, 26, 27, 28, 29.
        Holiday.objects.create(country="BR", date=date(2027, 1, 1), name="New Year's Day", source="test")
        Holiday.objects.create(country="BR", date=date(2027, 12, 25), name="Christmas", source="test")

    def test_weekends_and_holidays_are_not_business_days(self):
        self.assertFalse(is_business_day("BR", date(2027, 1, 1)))  # holiday on a Friday
        self.assertFalse(is_business_day("BR", date(2027, 1, 2)))  # Saturday
        self.assertTrue(is_business_day("BR", date(2027, 1, 4)))

    def test_the_nth_business_day_skips_weekends_and_holidays(self):
        self.assertEqual(nth_business_day("BR", 2027, 1, 1), date(2027, 1, 4))
        self.assertEqual(nth_business_day("BR", 2027, 1, 5), date(2027, 1, 8))
        self.assertEqual(nth_business_day("BR", 2027, 1, 6), date(2027, 1, 11))

    def test_a_day_past_the_last_business_day_falls_on_it(self):
        self.assertEqual(nth_business_day("BR", 2027, 1, 23), date(2027, 1, 29))

    def test_no_country_counts_monday_to_friday_only(self):
        # Igor, 2026-12-28: an empty country list means no holiday question; 1 Jan 2027 (Friday) counts.
        self.assertEqual(nth_business_day([], 2027, 1, 5), date(2027, 1, 7))
        self.assertTrue(is_business_day([], date(2027, 1, 1)))
        self.assertFalse(is_business_day([], date(2027, 1, 2)))

    def test_a_holiday_of_any_named_country_is_not_a_business_day(self):
        Holiday.objects.create(country="US", date=date(2027, 1, 4), name="Test holiday", source="test")
        self.assertFalse(is_business_day(["BR", "US"], date(2027, 1, 4)))
        self.assertEqual(nth_business_day(["BR", "US"], 2027, 1, 1), date(2027, 1, 5))

    def test_a_year_without_imported_holidays_is_refused(self):
        with self.assertRaisesMessage(DomainError, "No holidays are imported for this country and year."):
            nth_business_day("BR", 2030, 1, 5)

    def test_a_business_day_must_be_between_1_and_23(self):
        with self.assertRaisesMessage(DomainError, "Enter a business day between 1 and 23."):
            nth_business_day("BR", 2027, 1, 0)
