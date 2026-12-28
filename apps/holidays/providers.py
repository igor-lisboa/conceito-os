"""Holiday providers: read a local file and return holiday records (CAL-041, CAL-042; D-156).

A provider only reads. The import command decides what to store. The only network call is `fetch_openholidays`, which
the import command makes when it is asked to (no file given); request handling never touches the network.

Two providers exist:
- csv: a CSV file with a header row and the columns `date` (YYYY-MM-DD) and `name`. The country is given to the command.
- openholidays: the file `src/<cc>/holidays/holidays.public.csv` of https://github.com/openpotato/openholidaysapi.data
  (semicolon-separated: Id;Country;StartDate;EndDate;Type;RegionalScope;TemporalScope;Name). Only Public holidays of
  national scope are read (Claude's call, CAL-042); a multi-day holiday gives one record per day.
"""

import csv
import datetime as dt
import re
from dataclasses import dataclass
from pathlib import Path

from apps.core.countries import COUNTRIES
from apps.core.exceptions import DomainError

SOURCE_CSV = "csv"
SOURCE_OPENHOLIDAYS = "openholidays"
SOURCES = (SOURCE_CSV, SOURCE_OPENHOLIDAYS)

COUNTRY_CODES = {code for code, _calling, _name in COUNTRIES}
# OpenHolidays names look like "PT Natal,EN Christmas,DE Weihnachten": a comma before a two-letter language code.
_LANGUAGE_SPLIT = re.compile(r",(?=[A-Z]{2} )")
NAME_MAX_LENGTH = 200


@dataclass(frozen=True)
class HolidayRecord:
    country: str
    date: dt.date
    name: str
    source: str


def _clean_country(code):
    code = (code or "").strip().upper()
    if code not in COUNTRY_CODES:
        raise DomainError("Unknown country code.")
    return code


def _clean_name(name):
    name = " ".join((name or "").split())
    if not name:
        raise DomainError("A holiday needs a name.")
    return name[:NAME_MAX_LENGTH]


def read_csv(path, country):
    """CSV with a header row: `date` (YYYY-MM-DD) and `name`. Other columns are ignored."""
    path = Path(path)
    country = _clean_country(country)
    source = f"{SOURCE_CSV}:{path.name}"
    records = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = {(name or "").strip().lower() for name in (reader.fieldnames or [])}
        if not {"date", "name"} <= columns:
            raise DomainError("The CSV file needs the columns date and name.")
        for line in reader:
            normalized = {(key or "").strip().lower(): value for key, value in line.items()}
            try:
                day = dt.date.fromisoformat((normalized.get("date") or "").strip())
            except ValueError:
                raise DomainError("A date in the CSV file is not YYYY-MM-DD.") from None
            records.append(HolidayRecord(country, day, _clean_name(normalized.get("name")), source))
    return records


def _english_or_first(names):
    """The English name when the file has one, otherwise the first name listed."""
    parts = [part.strip() for part in _LANGUAGE_SPLIT.split(names or "") if part.strip()]
    for part in parts:
        if part.startswith("EN "):
            return part[3:]
    if not parts:
        return ""
    first = parts[0]
    return first[3:] if re.match(r"[A-Z]{2} ", first) else first


def read_openholidays(path, country):
    """The OpenHolidays file for one country. Keeps Public, national holidays; a multi-day one gives each day."""
    path = Path(path)
    country = _clean_country(country)
    source = f"{SOURCE_OPENHOLIDAYS}:{path.name}"
    records = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter=";")
        required = {"Country", "StartDate", "EndDate", "Type", "RegionalScope", "Name"}
        if not required <= set(reader.fieldnames or []):
            raise DomainError("The file is not an OpenHolidays holidays file.")
        for line in reader:
            if (line["Country"] or "").strip().upper() != country:
                continue
            if line["Type"] != "Public" or line["RegionalScope"] != "National":
                continue
            first = dt.date.fromisoformat(line["StartDate"])
            last = dt.date.fromisoformat(line["EndDate"]) if line["EndDate"] else first
            name = _clean_name(_english_or_first(line["Name"]))
            day = first
            while day <= last:
                records.append(HolidayRecord(country, day, name, source))
                day += dt.timedelta(days=1)
    if not records:
        raise DomainError("No public national holidays for this country in the file.")
    return records


OPENHOLIDAYS_URL = (
    "https://raw.githubusercontent.com/openpotato/openholidaysapi.data/develop/src/{cc}/holidays/holidays.public.csv"
)
FETCH_TIMEOUT_SECONDS = 30


def openholidays_url(country):
    """The public holidays file of one country in the OpenHolidays data repository."""
    return OPENHOLIDAYS_URL.format(cc=_clean_country(country).lower())


def fetch_openholidays(country, destination, url=None):
    """Download the OpenHolidays file of one country into `destination` (a directory) and return its path.

    Only the import command calls this, and only when asked. Raises DomainError when the download fails.
    """
    import urllib.error
    import urllib.request

    target_url = url or openholidays_url(country)
    if not target_url.startswith("https://"):
        raise DomainError("The holidays file must be fetched over https.")
    path = Path(destination) / f"openholidays-{_clean_country(country).lower()}.csv"
    try:
        with urllib.request.urlopen(target_url, timeout=FETCH_TIMEOUT_SECONDS) as response:  # noqa: S310 - https only
            content = response.read()
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise DomainError("The holidays file could not be downloaded.") from error
    path.write_bytes(content)
    return path


def read_records(source, path, country):
    if source == SOURCE_CSV:
        return read_csv(path, country)
    if source == SOURCE_OPENHOLIDAYS:
        return read_openholidays(path, country)
    raise DomainError("Unknown holiday source.")
