"""Breadcrumbs show on desktop (SCR-001, UXC-27). The hidden default must come before the desktop rule.

Found by the UI flow test of 2026-12-23 (finding 12): the trail never showed because the later default
rule overrode the desktop one. A source check on the stylesheet order; the rendered result is a browser check.
"""

from pathlib import Path

from django.test import SimpleTestCase

ROOT = Path(__file__).resolve().parents[3]


class BreadcrumbCssTests(SimpleTestCase):
    def test_the_hidden_default_comes_before_the_desktop_rule(self):
        css = (ROOT / "web/static/css/app.css").read_text(encoding="utf-8")

        hidden = css.index(".breadcrumbs { display: none; }")
        desktop = css.index(".breadcrumbs { display: block; }")
        self.assertLess(hidden, desktop)
