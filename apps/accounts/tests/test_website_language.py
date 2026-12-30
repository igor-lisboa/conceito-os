"""One language control: choosing the website language also sets the email language (NTF-010)."""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.core.testing import make_membership, make_organization


class WebsiteLanguageTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.membership = make_membership(self.agency, Role.CREATIVE)
        self.user = self.membership.user
        self.client.force_login(self.user)

    def test_choosing_a_language_also_sets_the_email_language(self):
        self.client.post(reverse("website_language"), {"language": "en", "next": "/accounts/account/"})

        self.user.refresh_from_db()
        self.assertEqual(self.user.language, "en")

    def test_switching_back_to_portuguese_sets_the_email_language_to_pt_br(self):
        self.client.post(reverse("website_language"), {"language": "en", "next": "/"})
        self.client.post(reverse("website_language"), {"language": "pt-br", "next": "/"})

        self.user.refresh_from_db()
        self.assertEqual(self.user.language, "pt-br")

    def test_an_unknown_language_changes_nothing_on_the_account(self):
        self.client.post(reverse("website_language"), {"language": "fr", "next": "/"})

        self.user.refresh_from_db()
        self.assertEqual(self.user.language, "")

    def test_the_language_endpoint_only_takes_post(self):
        self.assertEqual(self.client.get(reverse("website_language")).status_code, 405)

    # NFR-001
    def test_anonymous_people_change_the_website_language_only(self):
        self.client.logout()

        response = self.client.post(reverse("website_language"), {"language": "en", "next": "/"})

        self.assertEqual(response.status_code, 302)
        self.user.refresh_from_db()
        self.assertEqual(self.user.language, "")

    def test_the_account_forms_have_no_language_field(self):
        response = self.client.get(reverse("account"))

        self.assertNotIn("language", response.context["profile"].fields)
        self.assertContains(response, "website language")


class SignedInLoginPageTests(TestCase):
    # AUTH-026: a signed-in person opening the sign-in page goes to the dashboard.
    def test_a_signed_in_person_is_not_shown_the_sign_in_page_again(self):
        membership = make_membership(make_organization(), Role.OWNER)
        self.client.force_login(membership.user)

        response = self.client.get(reverse("login"))

        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)
