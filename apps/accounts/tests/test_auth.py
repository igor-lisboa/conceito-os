"""Sign-in by email, password recovery, welcome email and the first administrator."""

import re
from unittest import mock

from django.core import mail
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User


class EmailSignInTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ana", email="ana@conceito.com.br", password="Senha-Forte-2026!")

    # AUTH-001: sign-in uses the email address only; a username does not sign in.
    def test_signs_in_with_the_email_address(self):
        self.assertTrue(self.client.login(username="ana@conceito.com.br", password="Senha-Forte-2026!"))

    def test_email_is_case_insensitive(self):
        self.assertTrue(self.client.login(username="ANA@Conceito.com.br", password="Senha-Forte-2026!"))

    def test_username_no_longer_signs_in(self):
        # TD-S5, decided 2026-11-16: email is the only way in.
        self.assertFalse(self.client.login(username="ana", password="Senha-Forte-2026!"))

    def test_wrong_password_is_refused(self):
        self.assertFalse(self.client.login(username="ana@conceito.com.br", password="errada"))

    def test_login_page_asks_for_email(self):
        response = self.client.get(reverse("login"))
        self.assertContains(response, 'name="username"')
        self.assertContains(response, "Email")

    def test_two_accounts_cannot_share_an_email(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user("outra", email="ANA@conceito.com.br", password="x")


class PasswordRecoveryTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("bia", email="bia@conceito.com.br", password="Antiga-Senha-2026!")

    def reset_link_from_outbox(self):
        body = mail.outbox[0].body
        match = re.search(r"(/accounts/password/reset/[^/\s]+/[^/\s]+/)", body)
        self.assertIsNotNone(match, "the email must contain the reset link")
        return match.group(1)

    def test_request_sends_one_email_with_a_link(self):
        response = self.client.post(reverse("password_reset"), {"email": "bia@conceito.com.br"})

        self.assertRedirects(response, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["bia@conceito.com.br"])
        self.reset_link_from_outbox()

    def test_unknown_email_gets_the_same_answer_and_no_email(self):
        # Same redirect for unknown emails, so the form cannot be used to discover accounts.
        response = self.client.post(reverse("password_reset"), {"email": "ninguem@conceito.com.br"})

        self.assertRedirects(response, reverse("password_reset_done"))
        self.assertEqual(mail.outbox, [])

    def test_the_link_sets_a_new_password_that_then_works(self):
        self.client.post(reverse("password_reset"), {"email": "bia@conceito.com.br"})
        link = self.reset_link_from_outbox()

        landing = self.client.get(link, follow=True)
        final_url = landing.redirect_chain[-1][0]
        self.client.post(
            final_url,
            {"new_password1": "Nova-Senha-2026!", "new_password2": "Nova-Senha-2026!"},
        )

        self.assertFalse(self.client.login(username="bia@conceito.com.br", password="Antiga-Senha-2026!"))
        self.assertTrue(self.client.login(username="bia@conceito.com.br", password="Nova-Senha-2026!"))

    def test_a_used_link_cannot_be_used_again(self):
        self.client.post(reverse("password_reset"), {"email": "bia@conceito.com.br"})
        link = self.reset_link_from_outbox()
        final_url = self.client.get(link, follow=True).redirect_chain[-1][0]
        self.client.post(final_url, {"new_password1": "Nova-Senha-2026!", "new_password2": "Nova-Senha-2026!"})

        response = self.client.get(link)

        self.assertContains(response, "invalid or has already been used")


class WelcomeEmailTests(TestCase):
    def test_new_user_with_email_receives_a_welcome_after_commit(self):
        with self.captureOnCommitCallbacks(execute=True):
            User.objects.create_user("carla", email="carla@conceito.com.br", password="x")

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, "Bem-vindo ao MídiaOS")
        self.assertIn("/accounts/login/", mail.outbox[0].body)

    def test_welcome_is_not_sent_when_the_transaction_rolls_back(self):
        with self.captureOnCommitCallbacks(execute=True):
            with self.assertRaises(RuntimeError), transaction.atomic():
                User.objects.create_user("dani", email="dani@conceito.com.br", password="x")
                raise RuntimeError("something failed after the insert")

        self.assertEqual(mail.outbox, [])

    def test_updating_an_existing_user_sends_nothing(self):
        user = User.objects.create_user("eva", email="eva@conceito.com.br", password="x")
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            user.first_name = "Eva"
            user.save()

        self.assertEqual(mail.outbox, [])

    def test_a_failing_mail_server_does_not_break_creating_the_account(self):
        with mock.patch("apps.accounts.emails.send_mail", side_effect=OSError("smtp down")):
            with self.assertLogs("apps.accounts.emails", level="ERROR") as logs:
                with self.captureOnCommitCallbacks(execute=True):
                    user = User.objects.create_user("fabi", email="fabi@conceito.com.br", password="x")

        self.assertTrue(User.objects.filter(pk=user.pk).exists())
        self.assertIn("Could not send the welcome email", logs.output[0])


class _Silent:
    """Stand-in for stdout so the command output does not clutter the test log."""

    def write(self, text):
        return None
