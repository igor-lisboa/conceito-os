"""Forms show they are sending, and downloads never stay in that state (SCR-001).

The behaviour itself (a second tap sends nothing) is checked in a browser; these tests keep the pieces in place.
"""

import re
from pathlib import Path

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

WEB = Path(__file__).resolve().parents[3] / "web"


class SendingStateTests(TestCase):
    def test_every_page_has_the_status_line_and_the_script(self):
        page = self.client.get(reverse("login"))

        self.assertContains(page, 'id="sending-status"')
        self.assertContains(page, "js/app.js")


class DownloadFormTests(SimpleTestCase):
    def test_every_form_that_downloads_a_file_is_marked(self):
        found = 0
        for template in (WEB / "templates").rglob("*.html"):
            for form in re.findall(r"<form[^>]*data_export'[^>]*>", template.read_text(encoding="utf-8")):
                found += 1
                self.assertIn("data-download", form, template.name)
        self.assertGreaterEqual(found, 4)
