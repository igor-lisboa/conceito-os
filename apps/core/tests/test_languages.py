"""Every language of the site has every text, with its fields in place (NFR-001, NFR-002, D-218)."""

import re

import polib
from django.conf import settings
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse
from django.utils.translation import to_locale

from apps.accounts.models import EMAIL_LANGUAGE_CHOICES
from apps.core.testing import make_organization, make_owner

FIELD = re.compile(r"%\(\w+\)[sd]|\{\w*\}|</?\w+[^>]*>")
TRANSLATED = [code for code, _name in settings.LANGUAGES if code != "en"]


def catalogue(code, kind="po"):
    path = str(settings.LOCALE_PATHS[0] / to_locale(code) / "LC_MESSAGES" / f"django.{kind}")
    return {entry.msgid: entry.msgstr for entry in (polib.mofile(path) if kind == "mo" else polib.pofile(path))}


class CatalogueTests(SimpleTestCase):
    def test_every_language_has_the_same_texts_all_translated_and_compiled(self):
        texts = set(catalogue("pt-br"))
        for code in TRANSLATED:
            with self.subTest(language=code):
                own = catalogue(code)
                self.assertEqual(set(own) ^ texts, set())
                self.assertEqual([text for text, translation in own.items() if not translation.strip()], [])
                self.assertEqual(catalogue(code, "mo"), own)

    def test_a_translation_keeps_the_fields_of_the_text(self):
        for code in TRANSLATED:
            with self.subTest(language=code):
                wrong = [text for text, translation in catalogue(code).items()
                         if sorted(FIELD.findall(text)) != sorted(FIELD.findall(translation))]
                self.assertEqual(wrong, [])

    def test_a_role_is_written_in_the_masculine(self):
        for code in ("pt-br", "pt-pt"):
            words = " ".join(catalogue(code).values()).lower()
            self.assertNotRegex(words, r"propriet[áa]ria|\bdona\b")

    def test_emails_can_be_in_every_language_of_the_site(self):
        self.assertEqual(list(EMAIL_LANGUAGE_CHOICES), list(settings.LANGUAGES))


class ChoosingTests(TestCase):
    def test_each_language_can_be_chosen(self):
        for code, sign_in in (("pt-br", "Entrar"), ("pt-pt", "Iniciar sessão"), ("es", "Iniciar sesión"),
                              ("fr", "Se connecter"), ("it", "Accedi"), ("de", "Anmelden")):
            with self.subTest(language=code):
                self.client.post(reverse("website_language"), {"language": code, "next": reverse("login")})
                page = self.client.get(reverse("login"))
                self.assertContains(page, f'lang="{code}"')
                self.assertContains(page, sign_in)

    def test_a_browser_set_to_any_portuguese_gets_the_right_one(self):
        for header, code in (("pt-BR,pt;q=0.9", "pt-br"), ("pt", "pt-br"), ("pt-PT", "pt-pt"), ("fr-CA", "fr")):
            self.assertContains(self.client.get(reverse("login"), HTTP_ACCEPT_LANGUAGE=header), f'lang="{code}"')

    def test_a_device_in_another_language_gets_english(self):
        for header in ("ja,zh;q=0.8", "", "x" * 40):
            self.assertContains(self.client.get(reverse("login"), HTTP_ACCEPT_LANGUAGE=header), 'lang="en"')


class PersonTests(TestCase):
    def setUp(self):
        self.user = make_owner(make_organization()).user
        self.client.force_login(self.user)

    def page(self, client=None, **headers):
        return (client or self.client).get(reverse("account"), **headers)

    def test_the_first_visit_takes_the_language_of_the_device(self):
        self.assertContains(self.page(HTTP_ACCEPT_LANGUAGE="de-AT,de;q=0.9"), 'lang="de"')
        self.user.refresh_from_db()
        self.assertEqual(self.user.language, "de")

    def test_another_device_follows_the_person_and_not_the_device(self):
        self.client.post(reverse("website_language"), {"language": "it", "next": "/"})
        other = Client()
        other.force_login(self.user)
        self.assertContains(self.page(other, HTTP_ACCEPT_LANGUAGE="fr"), 'lang="it"')

    def test_a_device_that_says_nothing_shows_english_and_decides_nothing(self):
        self.assertContains(self.page(), 'lang="en"')
        self.user.refresh_from_db()
        self.assertEqual(self.user.language, "")
