"""No social network or tool password is stored anywhere (D-80, G-26, SEC-001, SEC-002).

Checks the model fields of the whole project: a field that would hold a social network or tool password
must not exist. Django's own login password on the user model is the only allowed `password` field.
"""

import re

from django.apps import apps
from django.test import SimpleTestCase

SOCIAL_OR_TOOL_SECRET = re.compile(
    r"(instagram|tiktok|facebook|linkedin|youtube|twitter|social|network|rede|tool|ferramenta)"
    r".*(password|senha|secret|passwd)",
    re.IGNORECASE,
)


class NoSocialPasswordsTests(SimpleTestCase):
    def test_no_model_has_a_social_or_tool_password_field(self):
        offenders = [
            f"{model._meta.label}.{field.name}"
            for model in apps.get_models()
            for field in model._meta.get_fields()
            if SOCIAL_OR_TOOL_SECRET.search(field.name)
        ]

        self.assertEqual(offenders, [])

    def test_only_the_login_password_field_is_named_password(self):
        plain = [
            model._meta.label
            for model in apps.get_models()
            if any(field.name == "password" for field in model._meta.get_fields())
        ]

        self.assertEqual(plain, ["accounts.User"])
