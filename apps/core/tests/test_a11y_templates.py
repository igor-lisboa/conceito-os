"""Accessibility guards for the templates (WCAG 2.2 AA, code-level; NFR-010, delivery plan DLV-082).

These tests read the template files. They catch regressions the axe-core scan found or the code-level check
covers: named and keyboard-reachable scrollable boards, language and skip link, alt text on images, and a label
for every form control. The screen reader and keyboard walk-through are human checks and are not tested here.
"""

import re
from pathlib import Path

from django.test import SimpleTestCase

TEMPLATES = Path(__file__).resolve().parents[3] / "web" / "templates"


def read(name):
    return (TEMPLATES / name).read_text(encoding="utf-8")


def template_files():
    return sorted(TEMPLATES.rglob("*.html"))


class ScrollableRegionTests(SimpleTestCase):
    def test_production_board_is_a_named_focusable_region(self):
        # axe scrollable-region-focusable: the horizontally scrolling board must be reachable by keyboard.
        tag = re.search(r'<div class="board"[^>]*>', read("production/board.html")).group(0)
        self.assertIn('tabindex="0"', tag)
        self.assertIn('role="region"', tag)
        self.assertIn("aria-label=", tag)

    def test_lead_board_is_a_named_focusable_region(self):
        tag = re.search(r'<div class="lead-board"[^>]*>', read("crm/lead_board.html")).group(0)
        self.assertIn('tabindex="0"', tag)
        self.assertIn('role="region"', tag)
        self.assertIn("aria-label=", tag)


class DocumentStructureTests(SimpleTestCase):
    def test_base_template_sets_language_skip_link_and_main_landmark(self):
        base = read("base.html")
        self.assertIn('<html lang="{{ CURRENT_LANGUAGE }}">', base)
        self.assertIn('href="#conteudo"', base)
        self.assertIn('<main id="conteudo"', base)
        self.assertIn("<title>", base)


class FormControlTests(SimpleTestCase):
    CONTROL = re.compile(r"<(input|select|textarea)\b([^>]*)>", re.S)

    # NAV-006
    def test_every_visible_control_has_a_name(self):
        # A control needs a <label for>, a wrapping <label>, or aria-label/aria-labelledby.
        problems = []
        for path in template_files():
            source = path.read_text(encoding="utf-8")
            labelled_ids = set(re.findall(r'<label[^>]*\bfor=["\']([^"\']+)', source))
            for match in self.CONTROL.finditer(source):
                attrs = match.group(2)
                if re.search(r'type=["\'](hidden|submit|button)', attrs):
                    continue
                if "aria-label" in attrs or "aria-labelledby" in attrs:
                    continue
                id_match = re.search(r'\bid=["\']([^"\']+)', attrs)
                if id_match and id_match.group(1) in labelled_ids:
                    continue
                before = source[: match.start()]
                if before.rfind("<label") > before.rfind("</label>"):
                    continue
                problems.append(f"{path.name}: {match.group(0)[:80]}")
        self.assertEqual(problems, [])


class ImageAndButtonNameTests(SimpleTestCase):
    def test_every_image_has_alt_text(self):
        problems = []
        for path in template_files():
            for match in re.finditer(r"<img\b([^>]*)>", path.read_text(encoding="utf-8")):
                if "alt=" not in match.group(1):
                    problems.append(path.name)
        self.assertEqual(problems, [])

    def test_no_button_or_link_is_nameless(self):
        # Icon-only controls need aria-label or title; text (including {% trans %}) counts as a name.
        problems = []
        pattern = re.compile(r"<(button|a)\b([^>]*)>(.*?)</\1>", re.S)
        for path in template_files():
            for match in pattern.finditer(path.read_text(encoding="utf-8")):
                inner = re.sub(r"<[^>]+>", "", match.group(3), flags=re.S).strip()
                attrs = match.group(2)
                if not inner and "aria-label" not in attrs and "title=" not in attrs:
                    problems.append(f"{path.name}: {match.group(0)[:80]}")
        self.assertEqual(problems, [])
