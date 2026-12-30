"""The stylesheet uses tokens, and the design guide shows them (DSG-001, DSG-004, DSG-006, DSG-022)."""

import re

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.core.design_tokens import DARK, LIGHT, stylesheet, tokens
from apps.core.testing import make_organization, make_owner


class TokenTests(SimpleTestCase):
    def setUp(self):
        self.css = stylesheet()
        # The rules without the places that give a token its value.
        self.rules = re.sub(r"--[\w-]+:\s*[^;}]+", "", self.css)

    def values(self, name):
        return re.findall(r"(?<![\w-])" + name + r":\s*([^;}]+)", self.rules)

    def test_every_token_used_exists_and_every_token_is_used(self):
        defined = set(re.findall(r"(--[\w-]+)\s*:", self.css))
        used = set(re.findall(r"var\((--[\w-]+)", self.css))
        self.assertEqual(used - defined, set())
        self.assertEqual({name for name in defined - used if not name.startswith("--sidebar")}, set())

    def test_no_colour_is_written_outside_the_tokens(self):
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,8}\b(?=[\s;,)])|rgba?\([^)]*\)|hsla?\([^)]*\)", self.rules), [])

    def test_text_sizes_and_weights_are_tokens(self):
        # iOS zooms the page into a field with text under 16 px, so that one is fixed.
        allowed = re.compile(r"var\(--text-\d+\)|clamp\(.+\)|inherit|16px !important")
        self.assertEqual([value for value in self.values("font-size") if not allowed.fullmatch(value.strip())], [])
        self.assertEqual([value for value in self.values("font-weight") if "var(--weight-" not in value], [])

    def test_corners_and_gaps_are_tokens(self):
        """Corners up to 4 px and gaps over 24 px belong to one drawing or one page layout, so they stay in place."""
        corners = [int(px) for value in self.values("border-radius") for px in re.findall(r"(\d+)px", value)]
        gaps = [int(px) for value in self.values("(?:row-|column-)?gap") for px in re.findall(r"(\d+)px", value)]
        self.assertEqual([px for px in corners if px > 4], [])
        self.assertEqual([px for px in gaps if px <= 24], [])

    def test_the_dark_theme_gives_a_value_to_every_colour(self):
        def names(theme):
            return {name for name in tokens(theme) if name.startswith(("color-", "status-"))}

        self.assertEqual(names(LIGHT), names(DARK))
        self.assertGreater(len(names(LIGHT)), 25)

    def test_the_system_dark_theme_has_the_same_values_as_the_chosen_one(self):
        self.assertEqual(tokens(':root:not([data-theme="light"])'), tokens(DARK))

    def test_controls_have_every_state(self):
        for state in ("button:hover", "button:active", "button:focus-visible", "button:disabled",
                      "input:focus-visible", "input:disabled", 'input[aria-invalid="true"]'):
            self.assertIn(state, self.css)


class DesignGuideTests(TestCase):
    def test_the_platform_administrator_sees_tokens_and_states(self):
        self.client.force_login(get_user_model().objects.create_superuser("admin", "admin@example.com", "x"))
        page = self.client.get(reverse("design_guide"))
        for text in ("on-strong", "#103f49", "shadow-dialog", "text-13", "status-client", "errorlist", "disabled",
                     "message-warning", "empty-state"):
            self.assertContains(page, text)

    def test_nobody_else_opens_it(self):
        self.assertEqual(self.client.get(reverse("design_guide")).status_code, 302)
        self.client.force_login(make_owner(make_organization()).user)
        self.assertEqual(self.client.get(reverse("design_guide")).status_code, 403)
