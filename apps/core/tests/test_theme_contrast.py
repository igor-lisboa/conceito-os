"""Text colours meet WCAG AA contrast (4.5:1) in both themes (DSG-002, NFR-010, D-23).

The colours are read from web/static/css/app.css, so the test follows the stylesheet.
"""

import re
from pathlib import Path

from django.test import SimpleTestCase

from apps.core.design_tokens import TEXT_PAIRS, contrast
from apps.tasks.models import TaskTag

CSS = Path(__file__).resolve().parents[3] / "web" / "static" / "css" / "app.css"


def tokens(block):
    return dict(re.findall(r"--color-([a-z-]+):\s*(#[0-9a-fA-F]{6});", block))


def block_after(css, selector):
    start = css.index(selector)
    return css[start:css.index("}", start)]


class ThemeContrastTests(SimpleTestCase):
    def setUp(self):
        self.css = CSS.read_text(encoding="utf-8")

    def check(self, palette, theme):
        failures = []
        for text, surface in TEXT_PAIRS:
            ratio = contrast(palette[text], palette[surface])
            if ratio < 4.5:
                failures.append(f"{theme}: {text} on {surface} is {ratio:.2f}:1")
        self.assertEqual(failures, [])

    def test_light_theme_meets_aa(self):
        self.check(tokens(block_after(self.css, ":root {")), "light")

    # DSG-019 (the pair on-strong on strong)
    def test_dark_theme_meets_aa(self):
        self.check(tokens(block_after(self.css, ':root[data-theme="dark"]')), "dark")

    def test_input_borders_have_non_text_contrast_in_both_themes(self):
        for selector in (":root {", ':root[data-theme="dark"]'):
            palette = tokens(block_after(self.css, selector))
            for surface in ("surface", "background"):
                self.assertGreaterEqual(contrast(palette["input-border"], palette[surface]), 3)

    # DSG-009, DSG-017, DSG-018: the six agenda tags use these stage colours too.
    def test_every_stage_and_tag_colour_is_visible_on_a_card_in_both_themes(self):
        cards = {theme: tokens(block_after(self.css, selector))["surface"] for theme, selector in (
            ("light", ":root {"), ("dark", ':root[data-theme="dark"]'))}
        dark_start = self.css.index("/* Dark theme stage colours")
        blocks = {"light": self.css[:dark_start], "dark": self.css[dark_start:]}
        for theme, css in blocks.items():
            stages = dict(re.findall(r"--status-([a-z]+):\s*(#[0-9a-fA-F]{6});", css))
            self.assertGreaterEqual(len(stages), 13, theme)
            weak = {name: colour for name, colour in stages.items() if contrast(colour, cards[theme]) < 3}
            self.assertEqual(weak, {}, theme)
        tags = set(re.findall(r"\.task-chip\.tag-([a-z]+)", self.css))
        self.assertEqual(tags, set(TaskTag.values))

    def test_the_dark_theme_is_used_when_the_system_asks_for_it(self):
        self.assertIn('@media (prefers-color-scheme: dark)', self.css)
        self.assertIn(':root:not([data-theme="light"])', self.css)

    # DSG-001
    def test_the_stylesheet_has_no_hard_coded_white_surfaces(self):
        self.assertNotIn("#fff;", self.css)
