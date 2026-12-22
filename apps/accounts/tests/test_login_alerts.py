"""Failed sign-ins are logged, without the username or the password (DLV-085, D-100)."""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.core.testing import make_membership, make_organization

PASSWORD = "senha-de-teste-123"


class FailedSignInLogTests(TestCase):
    def setUp(self):
        self.agency = make_organization("Agência Log")
        self.owner = make_membership(self.agency, Role.OWNER, username="dona-log")

    def test_a_wrong_password_is_logged_without_the_secrets(self):
        with self.assertLogs("apps.accounts.signals", level="WARNING") as captured:
            self.client.post(reverse("login"), {"username": self.owner.user.email, "password": "senha-errada-xyz"})

        text = "\n".join(captured.output)
        self.assertIn("Failed sign-in attempt", text)
        self.assertNotIn(self.owner.user.email, text)
        self.assertNotIn("senha-errada-xyz", text)

    def test_a_successful_sign_in_is_not_logged_as_a_failure(self):
        self.owner.user.set_password(PASSWORD)
        self.owner.user.save()
        with self.assertNoLogs("apps.accounts.signals", level="WARNING"):
            response = self.client.post(reverse("login"), {"username": self.owner.user.email, "password": PASSWORD})
        self.assertEqual(response.status_code, 302)
