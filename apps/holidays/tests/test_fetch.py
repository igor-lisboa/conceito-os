"""The holiday import can download the OpenHolidays file (CAL-042). The network is mocked: no test calls GitHub."""

import io
import tempfile
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase

from apps.core.exceptions import DomainError
from apps.holidays.models import Holiday
from apps.holidays.providers import fetch_openholidays, openholidays_url

SAMPLE = (
    "Id;Country;StartDate;EndDate;Type;RegionalScope;TemporalScope;Name\n"
    "1;BR;2027-01-01;;Public;National;;PT Confraternização Universal,EN New Year's Day\n"
    "2;BR;2027-02-16;2027-02-17;Optional;National;;PT Carnaval,EN Carnival\n"
).encode()


class OpenHolidaysUrlTests(SimpleTestCase):
    def test_the_default_url_is_the_public_file_of_the_country(self):
        self.assertEqual(
            openholidays_url("br"),
            "https://raw.githubusercontent.com/openpotato/openholidaysapi.data/develop/"
            "src/br/holidays/holidays.public.csv",
        )

    def test_an_unknown_country_has_no_url(self):
        with self.assertRaises(DomainError):
            openholidays_url("XX")


class FetchTests(SimpleTestCase):
    def test_the_download_is_written_to_the_destination_folder(self):
        response = mock.MagicMock()
        response.read.return_value = SAMPLE
        response.__enter__.return_value = response
        opener = mock.patch("urllib.request.urlopen", return_value=response)
        with tempfile.TemporaryDirectory() as folder, opener as opened:
            path = fetch_openholidays("BR", folder)
            self.assertEqual(path.read_bytes(), SAMPLE)
        self.assertIn("/src/br/holidays/holidays.public.csv", opened.call_args.args[0])

    def test_a_plain_http_address_is_refused(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(DomainError):
            fetch_openholidays("BR", folder, url="http://example.test/holidays.csv")

    def test_a_failed_download_is_a_domain_error(self):
        import urllib.error

        with tempfile.TemporaryDirectory() as folder, mock.patch(
            "urllib.request.urlopen", side_effect=urllib.error.URLError("offline")
        ), self.assertRaises(DomainError):
            fetch_openholidays("BR", folder)


class ImportCommandFetchTests(TestCase):
    def run_command(self, *args):
        out = io.StringIO()
        call_command("import_holidays", *args, stdout=out)
        return out.getvalue()

    def test_the_command_downloads_and_imports_when_no_file_is_given(self):
        response = mock.MagicMock()
        response.read.return_value = SAMPLE
        response.__enter__.return_value = response
        with mock.patch("urllib.request.urlopen", return_value=response):
            output = self.run_command("--source", "openholidays", "--country", "BR")
        self.assertIn("Downloading", output)
        self.assertEqual(Holiday.objects.filter(country="BR").count(), 1)

    def test_a_file_and_a_url_together_are_refused(self):
        with self.assertRaises(CommandError):
            call_command(
                "import_holidays", "--source", "openholidays", "--country", "BR",
                "--file", "x.csv", "--url", "https://example.test/x.csv",
            )

    def test_the_csv_source_still_needs_a_file(self):
        with self.assertRaises(CommandError):
            call_command("import_holidays", "--source", "csv", "--country", "BR")
