"""DLV-010 input masks: the amount reader, the masked client fields, the money check and the caption counter."""

from decimal import Decimal

from django.test import SimpleTestCase

from apps.clients.forms import ClientAdministrativeForm, ClientForm
from apps.core.numbers import parse_money
from apps.production.forms import ContentVersionForm


class ParseMoneyTests(SimpleTestCase):
    # NFR-004
    def test_reads_brazilian_format(self):
        self.assertEqual(parse_money("1.500,00"), Decimal("1500.00"))
        self.assertEqual(parse_money("R$ 1.234,56"), Decimal("1234.56"))

    def test_reads_english_format_too(self):
        self.assertEqual(parse_money("1,500.00"), Decimal("1500.00"))
        self.assertEqual(parse_money("1500.5"), Decimal("1500.50"))

    def test_thousands_without_decimals(self):
        self.assertEqual(parse_money("1.500"), Decimal("1500.00"))
        self.assertEqual(parse_money("12"), Decimal("12.00"))

    def test_last_separator_with_one_digit_is_the_decimal_point(self):
        self.assertEqual(parse_money("12,345,6"), Decimal("12345.60"))

    def test_rejects_text_and_broken_separators(self):
        for text in ["abc", "1,2,3", "1.2345", "-5", ""]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_money(text)


class ClientFormMasksTests(SimpleTestCase):
    def test_phone_and_cnpj_are_masked_with_examples(self):
        form = ClientForm()
        expected = {"phone": "phone", "cnpj": "cnpj"}
        for field, mask in expected.items():
            widget = form.fields[field].widget
            # The phone is a country selector and a number: the number input carries the mask.
            attrs = widget.widgets[1].attrs if hasattr(widget, "widgets") else widget.attrs
            with self.subTest(field=field):
                self.assertEqual(attrs["data-mask"], mask)
                self.assertTrue(attrs["placeholder"].startswith("Ex: "))

    def test_cnpj_keeps_its_stored_length_and_postal_code_is_free_text(self):
        form = ClientForm()
        self.assertEqual(form.fields["cnpj"].max_length, 18)
        self.assertEqual(form.fields["postal_code"].max_length, 20)
        self.assertNotIn("data-mask", form.fields["postal_code"].widget.attrs)


class MonthlyFeeTests(SimpleTestCase):
    def test_money_mask_is_on_the_field(self):
        form = ClientAdministrativeForm()
        self.assertEqual(form.fields["monthly_fee"].widget.attrs["data-mask"], "money")

    def test_typed_amount_is_stored_as_decimal(self):
        form = ClientAdministrativeForm(data={"monthly_fee": "R$ 1.500,00"})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["monthly_fee"], Decimal("1500.00"))

    def test_empty_fee_stays_empty(self):
        form = ClientAdministrativeForm(data={"monthly_fee": ""})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertIsNone(form.cleaned_data["monthly_fee"])

    def test_negative_or_unreadable_fee_is_refused(self):
        for value in ["-5", "abc", "10000000000"]:
            with self.subTest(value=value):
                form = ClientAdministrativeForm(data={"monthly_fee": value})
                self.assertFalse(form.is_valid())
                self.assertIn("monthly_fee", form.errors)


class CaptionCounterTests(SimpleTestCase):
    def test_caption_carries_the_live_counter_labels(self):
        attrs = ContentVersionForm().fields["caption"].widget.attrs
        self.assertEqual(attrs["data-counter"], "true")
        self.assertEqual(str(attrs["data-counter-one"]), "1 character")
        self.assertEqual(str(attrs["data-counter-other"]), "__COUNT__ characters")


class MaskScriptLoadedTests(SimpleTestCase):
    def test_base_template_loads_the_mask_script(self):
        from django.template.loader import get_template

        source = get_template("base.html").template.source
        self.assertIn("js/input-masks.js", source)
