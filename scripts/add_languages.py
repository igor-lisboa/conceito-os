"""Add new texts to the catalogue of every language.

Usage: python scripts/add_languages.py new-texts.jsonl
Each line of the file is one text in the seven languages, in this order:
    ["English", "pt-BR", "pt-PT", "es", "fr", "it", "de"]
A text that a catalogue already has is not changed. Compile afterwards with scripts/compile_translations.py.
"""

import json
import sys
from pathlib import Path

import polib

LOCALE_DIR = Path(__file__).resolve().parent.parent / "web" / "locale"
ORDER = ("pt_BR", "pt_PT", "es", "fr", "it", "de")


def main(path):
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    if wrong := [row[0] for row in rows if len(row) != len(ORDER) + 1 or not all(row)]:
        print("These lines do not have the seven texts:", wrong)
        return 1
    for column, language in enumerate(ORDER, start=1):
        file = LOCALE_DIR / language / "LC_MESSAGES" / "django.po"
        catalogue = polib.pofile(str(file))
        known = {entry.msgid for entry in catalogue}
        new = [row for row in rows if row[0] not in known]
        catalogue.extend(polib.POEntry(msgid=row[0], msgstr=row[column]) for row in new)
        catalogue.save(str(file))
        print(f"{language}: {len(new)} added")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
