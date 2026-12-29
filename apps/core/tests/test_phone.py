"""Phone with a country selector (UXC-02, UXC-35, DLV-217).

The stored value keeps the country code: "+55 (11) 91234-5678". A number typed with its own "+" keeps that code.
"""

from pathlib import Path

from django import forms
from django.test import SimpleTestCase

from apps.core.phone import PhoneField, compose_phone, phone_error, split_phone


class PhoneRulesTests(SimpleTestCase):
    def test_a_stored_brazilian_number_is_split_into_code_and_number(self):
        self.assertEqual(split_phone("+55 (11) 91234-5678"), ("55", "(11) 91234-5678"))

    def test_a_longer_code_is_matched_before_a_shorter_one(self):
        self.assertEqual(split_phone("+351 21 000 0000"), ("351", "21 000 0000"))

    def test_an_unknown_code_keeps_its_plus_in_the_number(self):
        self.assertEqual(split_phone("+672 1234 5678"), ("55", "+672 1234 5678"))

    def test_a_number_without_a_plus_uses_the_selected_code(self):
        self.assertEqual(compose_phone("351", "21 000 0000"), "+351 21 000 0000")

    def test_a_typed_plus_number_ignores_the_selector(self):
        self.assertEqual(compose_phone("55", "+1 415 555 0100"), "+1 415 555 0100")

    def test_an_empty_number_stores_nothing(self):
        self.assertEqual(compose_phone("55", "   "), "")

    def test_too_few_or_too_many_digits_are_refused(self):
        self.assertIsNotNone(phone_error("+55 12"))
        self.assertIsNotNone(phone_error("+" + "1" * 16))

    def test_letters_are_refused(self):
        self.assertIsNotNone(phone_error("+55 call me"))

    def test_a_reasonable_number_is_accepted(self):
        self.assertIsNone(phone_error("+55 (11) 91234-5678"))
        self.assertIsNone(phone_error(""))


class PhoneFieldTests(SimpleTestCase):
    class Form(forms.Form):
        phone = PhoneField(label="Phone")

    def test_the_field_returns_one_string_with_the_country_code(self):
        form = self.Form({"phone_0": "351", "phone_1": "21 000 0000"})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["phone"], "+351 21 000 0000")

    def test_an_empty_phone_is_allowed(self):
        form = self.Form({"phone_0": "55", "phone_1": ""})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["phone"], "")

    def test_an_invalid_number_is_refused_on_the_field(self):
        form = self.Form({"phone_0": "55", "phone_1": "12"})
        self.assertFalse(form.is_valid())
        self.assertIn("phone", form.errors)

    def test_the_widget_shows_the_stored_code_and_number(self):
        form = self.Form(initial={"phone": "+351 21 000 0000"})
        html = str(form["phone"])
        self.assertIn('<option value="351" selected', html)
        self.assertIn('value="21 000 0000"', html)


class CountryPickerTests(SimpleTestCase):
    """The full country list with flags and codes, searchable (UXC-02; Igor, 2026-12-23)."""

    def select_html(self):
        return str(PhoneField(label="Phone").widget.widgets[0].render("phone_0", "55"))

    def test_every_country_is_offered_and_brazil_is_first(self):
        from apps.core.countries import COUNTRIES

        html = self.select_html()

        self.assertGreaterEqual(html.count("<option "), len(COUNTRIES))
        self.assertLess(html.index('value="55"'), html.index('value="93"'))

    def test_each_option_carries_its_flag_code_and_search_text(self):
        html = self.select_html()

        self.assertIn('data-iso="PT"', html)
        self.assertIn('data-search="', html)
        self.assertIn("portugal +351 pt +351", html)
        self.assertIn("\U0001F1F5\U0001F1F9 Portugal +351", html)

    def test_the_selector_is_marked_for_the_picker(self):
        html = self.select_html()

        self.assertIn("data-country-picker", html)
        self.assertIn("data-country-no-results", html)

    def test_the_closed_picker_shows_the_flag_and_the_code_only(self):
        self.assertIn('data-short="\U0001F1F5\U0001F1F9 +351"', self.select_html())
        self.assertIn('data-note="+351"', self.select_html())

    def test_the_picker_script(self):
        script = (Path(__file__).resolve().parents[3] / "web/static/js/picker.js").read_text(encoding="utf-8")

        self.assertIn("select[data-country-picker]", script)
        self.assertIn('role", "combobox"', script)
