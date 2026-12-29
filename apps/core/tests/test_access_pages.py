"""The public pages and the pages of access share one look (NAV-015, SCR-030, D-195)."""

from django.test import TestCase
from django.urls import reverse
from django.utils import translation


class AccessPageTests(TestCase):
    def tearDown(self):
        translation.activate("en")

    def test_the_brand_has_no_tagline(self):
        for name in ("landing", "contact", "login"):
            with self.subTest(page=name):
                self.assertNotContains(self.client.get(reverse(name)), "The system behind your strategy")

    def test_access_pages_use_the_same_card(self):
        for name in ("login", "password_reset", "password_reset_done", "password_reset_complete"):
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertContains(response, 'class="card access-card"')
                self.assertContains(response, "<h1", count=1)

    def test_the_sign_in_page_does_not_offer_to_sign_in_again(self):
        self.assertNotContains(self.client.get(reverse("login")), "header-signin")
        self.assertContains(self.client.get(reverse("contact")), "header-signin")

    def test_a_refused_sign_in_says_why_and_keeps_the_email_and_the_next_page(self):
        response = self.client.post(
            reverse("login"), {"username": "nobody@example.test", "password": "wrong", "next": "/clients/"})

        self.assertContains(response, 'role="alert"')
        self.assertContains(response, "nobody@example.test")
        self.assertContains(response, 'name="next" value="/clients/"')

    def test_an_unknown_reset_link_offers_a_new_one(self):
        response = self.client.get(reverse("password_reset_confirm", args=["x", "y-z"]))

        self.assertContains(response, reverse("password_reset"))
        self.assertNotContains(response, 'type="password"')

    def test_a_page_that_does_not_exist_uses_the_card_too(self):
        response = self.client.get("/nothing-here/")

        self.assertContains(response, "access-card", status_code=404)
