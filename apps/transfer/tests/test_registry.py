"""Nothing is forgotten: every table of the project has a decision about the copy (DTR-002, DTR-003)."""

from django.apps import apps
from django.test import SimpleTestCase, TestCase

from apps.accounts.fields import EncryptedSecretField
from apps.accounts.models import User
from apps.transfer.registry import BY_LABEL, COPIED, MATCHED, NOT_COPIED, USER_LEFT_OUT, columns_of, rows_of

from .sample import Sample

HOW_TO_FIX = "Add it to COPIED, MATCHED or NOT_COPIED in apps/transfer/registry.py (specs/modules/data-transfer.md)."


class RegistryTests(SimpleTestCase):
    def test_every_table_of_the_project_is_in_exactly_one_list(self):
        tables = {
            model._meta.label for model in apps.get_models(include_auto_created=True)
            if model.__module__.startswith("apps.")
        }
        listed = [*BY_LABEL, *MATCHED, *NOT_COPIED]
        self.assertEqual(tables - set(listed), set(), HOW_TO_FIX)
        self.assertEqual(set(listed) - tables, set(), "This table no longer exists.")
        self.assertEqual(len(listed), len(set(listed)), "A table is in two lists.")

    def test_a_table_comes_after_the_tables_it_points_to(self):
        known = {"accounts.Organization", *MATCHED}
        for copied in COPIED:
            for field in columns_of(copied.model):
                if field.related_model:
                    self.assertIn(field.related_model._meta.label, known, f"{copied.label}.{field.name}")
            known.add(copied.label)

    def test_no_secret_travels(self):
        """DTR-006."""
        left_out = {copied.model: copied.left_out for copied in COPIED}
        left_out[User] = USER_LEFT_OUT
        for model, names in left_out.items():
            for field in columns_of(model, names):
                self.assertNotIsInstance(field, EncryptedSecretField, f"{model._meta.label}.{field.name}")
                for word in ("password", "secret", "token"):
                    self.assertNotIn(word, field.name, f"{model._meta.label}.{field.name}")


class SampleTests(TestCase):
    def test_the_round_trip_sample_has_a_record_in_every_copied_table(self):
        sample = Sample()
        empty = [copied.label for copied in COPIED if not rows_of(copied, sample.client).exists()]
        self.assertEqual(empty, [], "Add a record to apps/transfer/tests/sample.py, so the round trip proves it.")
