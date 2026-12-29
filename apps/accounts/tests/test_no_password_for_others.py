"""Nobody sets a password for another person (AUTH-032).

Sign-in never tells which accounts exist (AUTH-002, SEC-001).
"""

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from apps.core.testing import make_membership, make_organization, make_owner

from ..roles import Role


class AdminPasswordTests(TestCase):
    """The platform administration (/admin/) shows accounts but never a way to type someone's password."""

    def setUp(self):
        self.agency = make_organization()
        administrator = make_owner(self.agency).user
        administrator.is_staff = administrator.is_superuser = True
        administrator.save()
        self.person = make_membership(self.agency, Role.CREATIVE, username="ana").user
        self.client.force_login(administrator)

    def test_the_password_page_of_another_account_is_refused(self):
        before = self.person.password
        address = reverse("admin:auth_user_password_change", args=[self.person.pk])

        self.assertEqual(self.client.get(address).status_code, 403)
        typed = {"password1": "Outra-senha-9!", "password2": "Outra-senha-9!", "usable_password": "true"}
        self.assertEqual(self.client.post(address, typed).status_code, 403)
        self.person.refresh_from_db()
        self.assertEqual(self.person.password, before)

    def test_the_account_page_opens_without_a_password_field(self):
        page = self.client.get(reverse("admin:accounts_user_change", args=[self.person.pk]))

        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, "id_password")

    def test_an_account_cannot_be_added_with_a_typed_password(self):
        self.assertEqual(self.client.get(reverse("admin:accounts_user_add")).status_code, 403)


class SignInErrorTests(TestCase):
    def setUp(self):
        cache.clear()
        self.person = make_owner(make_organization()).user
        self.person.set_password("Senha-certa-9!")
        self.person.save()

    def answer(self, email):
        response = self.client.post(reverse("login"), {"username": email, "password": "errada"})
        return response.status_code, response.context["form"].non_field_errors()

    def test_the_message_is_the_same_for_an_account_that_exists_and_one_that_does_not(self):
        self.assertEqual(self.answer(self.person.email), self.answer("ninguem@example.test"))

    def test_an_inactive_account_gets_the_same_message_too(self):
        self.person.is_active = False
        self.person.save()

        self.assertEqual(self.answer(self.person.email), self.answer("ninguem@example.test"))

    def test_the_limit_message_is_the_same_too(self):
        for _attempt in range(5):
            self.answer(self.person.email)
            self.answer("ninguem@example.test")

        known, unknown = self.answer(self.person.email), self.answer("ninguem@example.test")

        self.assertEqual(known[0], 429)
        self.assertEqual(known, unknown)
