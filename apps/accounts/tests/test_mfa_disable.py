"""Turning two-step sign-in off from the account page, with the password (AUTH-028)."""

import time

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import MFADevice
from apps.accounts.tests.test_mfa import rfc6238_code
from apps.core.models import AuditEvent
from apps.core.testing import make_organization, make_owner

PASSWORD = "Senha-Forte-2026!"


class MFADisableTests(TestCase):
    def setUp(self):
        cache.clear()
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.owner.user.set_password(PASSWORD)
        self.owner.user.save()
        self.client.force_login(self.owner.user)
        # Turn two-step sign-in on through the account page, as a person would.
        self.client.get(reverse("account"))
        device = MFADevice.objects.get(user=self.owner.user)
        self.client.post(reverse("mfa_setup"), {"code": rfc6238_code(device.secret, time.time())})
        self.device = MFADevice.objects.get(user=self.owner.user)
        self.assertTrue(self.device.confirmed)
        self.old_secret = self.device.secret

    def disable(self, password=PASSWORD):
        return self.client.post(reverse("mfa_disable"), {"password": password})

    def test_the_right_password_turns_it_off(self):
        response = self.disable()

        self.assertRedirects(response, reverse("account"))
        self.device.refresh_from_db()
        self.assertFalse(self.device.confirmed)

    def test_a_wrong_password_keeps_it_on(self):
        self.disable("errada")

        self.device.refresh_from_db()
        self.assertTrue(self.device.confirmed)

    def test_an_empty_password_keeps_it_on(self):
        self.disable("")

        self.device.refresh_from_db()
        self.assertTrue(self.device.confirmed)

    def test_the_secret_is_replaced_so_the_old_one_is_never_reused(self):
        self.disable()

        self.device.refresh_from_db()
        self.assertNotEqual(self.device.secret, self.old_secret)

    def test_after_turning_it_off_sign_in_no_longer_asks_for_a_code(self):
        self.disable()
        self.client.logout()

        self.client.post(reverse("login"), {"username": self.owner.user.email, "password": PASSWORD})

        self.assertEqual(self.client.get(reverse("home")).status_code, 200)

    def test_turning_it_off_is_audited(self):
        self.disable()

        self.assertTrue(AuditEvent.objects.filter(action="mfa.disabled", actor=self.owner.user).exists())

    def test_the_form_is_offered_only_while_it_is_on(self):
        self.assertContains(self.client.get(reverse("account")), "Turn off two-step sign-in")
        self.disable()
        self.assertNotContains(self.client.get(reverse("account")), "Turn off two-step sign-in")

    def test_password_alone_does_not_pass_the_code_step(self):
        # A stolen password signs in, but the account page and the disable endpoint are behind the code.
        self.client.logout()
        self.client.post(reverse("login"), {"username": self.owner.user.email, "password": PASSWORD})

        response = self.disable()

        self.assertRedirects(response, reverse("mfa_verify") + "?next=" + reverse("mfa_disable"),
                             fetch_redirect_response=False)
        self.device.refresh_from_db()
        self.assertTrue(self.device.confirmed)

    def test_when_it_is_not_on_nothing_changes(self):
        self.device.confirmed = False
        self.device.save()

        response = self.disable()

        self.assertRedirects(response, reverse("account"))
        self.assertFalse(AuditEvent.objects.filter(action="mfa.disabled").exists())


class TurnOffFormIsClosedTests(TestCase):
    """The turn-off form is closed until the person asks for it (same pattern as the password form)."""

    def setUp(self):
        cache.clear()
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.owner.user.set_password(PASSWORD)
        self.owner.user.save()
        self.client.force_login(self.owner.user)
        self.client.get(reverse("account"))
        device = MFADevice.objects.get(user=self.owner.user)
        self.client.post(reverse("mfa_setup"), {"code": rfc6238_code(device.secret, time.time())})

    def test_the_turn_off_form_is_closed_by_default(self):
        response = self.client.get(reverse("account"))

        self.assertContains(response, '<details class="account-disclosure" id="turn-off-two-step">')
        self.assertNotContains(response, 'id="turn-off-two-step" open')
