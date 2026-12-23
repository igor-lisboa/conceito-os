"""The WhatsApp support button stays at the bottom right, above the content (NAV-025, D-66).

A source check on the stylesheet: the placement is CSS, so the rendered position is still a browser check.
"""

from pathlib import Path

from django.test import SimpleTestCase

ROOT = Path(__file__).resolve().parents[3]


class WhatsAppPlacementTests(SimpleTestCase):
    def test_the_button_is_fixed_at_the_bottom_right(self):
        css = (ROOT / "web/static/css/app.css").read_text(encoding="utf-8")
        rule = css.split(".support-whatsapp {", 1)[1].split("}", 1)[0]

        self.assertIn("position: fixed", rule)
        self.assertIn("right: 16px", rule)
        self.assertIn("bottom: 16px", rule)
