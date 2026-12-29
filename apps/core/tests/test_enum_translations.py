"""Every label of an enum shown on a page has a pt-BR text (UI language rule, CLAUDE.md conventions).

Enum labels are not inside a gettext call, so the template check does not see them.
"""

import enum
import importlib
import inspect
import pkgutil

from django.test import SimpleTestCase
from django.utils import translation
from django.utils.translation import gettext

import apps

# The same word in both languages: names of networks and formats, and codes.
SAME_IN_BOTH = {
    "Instagram", "TikTok", "YouTube", "Facebook", "LinkedIn", "WhatsApp", "Telegram", "Twitter (X)",
    "Reels", "Story", "Shorts", "Lo-fi", "Manual", "Design", "Moodboard", "Link", "Portal", "Chat", "Logo", "Euro",
    "Onboarding", "Offboarding",
}


def enum_labels():
    for module_info in pkgutil.walk_packages(apps.__path__, "apps."):
        if any(part in module_info.name for part in (".tests", ".migrations", ".management", ".testing")):
            continue
        module = importlib.import_module(module_info.name)
        for name, found in inspect.getmembers(module, inspect.isclass):
            if issubclass(found, enum.Enum) and found.__module__ == module.__name__:
                for member in found:
                    if getattr(member, "label", None):
                        yield name, member.label


class EnumTranslationTests(SimpleTestCase):
    def test_every_label_is_translated(self):
        labels = list(enum_labels())
        self.assertGreater(len(labels), 50)  # guards the walker itself
        with translation.override("pt-br"):
            missing = sorted({
                f"{name}: {label}" for name, label in labels
                if str(label) not in SAME_IN_BOTH and self._in_english(label) == gettext(self._in_english(label))
            })
        self.assertEqual(missing, [])

    @staticmethod
    def _in_english(label):
        with translation.override("en"):
            return str(label)
