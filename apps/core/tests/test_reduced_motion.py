"""Reduced motion (D-87, MVP acceptance: birthday celebration row).

The birthday celebration is static for people who ask for reduced motion, and the site turns animations off
under the same setting. These are source checks: the real effect in a browser is still a manual check.
"""

from pathlib import Path

from django.test import SimpleTestCase

ROOT = Path(__file__).resolve().parents[3]


class ReducedMotionTests(SimpleTestCase):
    def read(self, relative):
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_the_stylesheet_turns_animations_off_for_reduced_motion(self):
        css = self.read("web/static/css/app.css")

        self.assertIn("@media (prefers-reduced-motion: reduce)", css)
        self.assertIn("animation: none !important", css)

    def test_the_celebration_checks_reduced_motion_and_draws_nothing_when_set(self):
        script = self.read("web/static/js/birthday.js")

        self.assertIn("matchMedia('(prefers-reduced-motion: reduce)')", script)
        self.assertIn("if (reduceMotion || !canvas.getContext) { canvas.remove(); return; }", script)
