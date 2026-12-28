"""Import a holiday snapshot from a local file (CAL-041, CAL-042; D-156).

Idempotent: running it again with the same file changes nothing. Rows are matched on country, date and name.
The network is used only here, and only when no file is given for the openholidays source (CAL-042).

Examples:
  python manage.py import_holidays --source csv --country BR --file holidays-2027.csv
  python manage.py import_holidays --source openholidays --country BR --file holidays.public.csv
  python manage.py import_holidays --source openholidays --country BR            # downloads the OpenHolidays file
"""

import tempfile

from django.core.management.base import BaseCommand, CommandError

from apps.core.exceptions import DomainError
from apps.holidays.models import Holiday
from apps.holidays.providers import SOURCE_OPENHOLIDAYS, SOURCES, fetch_openholidays, read_records


class Command(BaseCommand):
    help = "Import national holidays of one country from a CSV or OpenHolidays file (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument("--source", required=True, choices=SOURCES)
        parser.add_argument("--country", required=True, help="ISO 3166-1 alpha-2 code, for example BR.")
        parser.add_argument(
            "--file", help="Local file. Required for csv; for openholidays, leave it out to download the file."
        )
        parser.add_argument("--url", help="Download this OpenHolidays file instead of the default one (https only).")

    def _records(self, options):
        source, path = options["source"], options["file"]
        if options["url"] and path:
            raise DomainError("Give a file or a url, not both.")
        if path:
            return read_records(source, path, options["country"])
        if source != SOURCE_OPENHOLIDAYS:
            raise DomainError("A file is required for the csv source.")
        with tempfile.TemporaryDirectory() as folder:
            self.stdout.write("Downloading the OpenHolidays file...")
            downloaded = fetch_openholidays(options["country"], folder, url=options["url"])
            return read_records(source, downloaded, options["country"])

    def handle(self, *args, **options):
        try:
            records = self._records(options)
        except (DomainError, OSError) as error:
            raise CommandError(str(getattr(error, "message", error))) from None
        created = 0
        for record in records:
            _row, was_created = Holiday.objects.update_or_create(
                country=record.country,
                date=record.date,
                name=record.name,
                defaults={"source": record.source},
            )
            created += was_created
        self.stdout.write(
            f"Imported {len(records)} holiday days for {records[0].country if records else options['country']}: "
            f"{created} new, {len(records) - created} already there."
        )
