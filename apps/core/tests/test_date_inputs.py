"""A saved date shows in its field in both languages (NFR-004)."""

import re
from datetime import date
from pathlib import Path

from django import forms
from django.conf import settings
from django.test import SimpleTestCase
from django.utils import translation

from apps.core.date_inputs import DayInput, MonthInput
from apps.crm.forms import LeadForm


class DateInputTests(SimpleTestCase):
    def test_the_value_is_written_the_way_the_browser_reads_it(self):
        for language in ("en", "pt-br"):
            with translation.override(language):
                self.assertIn('type="date" name="d" value="2026-12-30"', DayInput().render("d", date(2026, 12, 30)))
                self.assertIn('type="month" name="m" value="2026-12"', MonthInput().render("m", date(2026, 12, 1)))

    def test_what_the_browser_sends_is_read_in_portuguese(self):
        with translation.override("pt-br"):
            self.assertEqual(forms.DateField(widget=DayInput()).clean("2026-12-30"), date(2026, 12, 30))

    def test_the_lead_form_uses_it(self):
        self.assertIsInstance(LeadForm.base_fields["lookup_date"].widget, DayInput)

    def test_no_form_writes_its_own_date_field(self):
        own = re.compile(r'DateInput\([^)]*"type": "(date|month)"')
        apps = Path(settings.BASE_DIR) / "apps"
        found = [
            str(path.relative_to(apps))
            for path in apps.rglob("*.py")
            if "tests" not in path.parts and own.search(path.read_text(encoding="utf-8"))
        ]
        self.assertEqual(found, [])
