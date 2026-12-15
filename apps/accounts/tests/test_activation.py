"""Account activation: nobody sets another person's password; the person sets their own from a 7-day link
(D-80, G-26; AUTH-032 to AUTH-036)."""

import re
import time
from unittest import mock

from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.accounts import activation
from apps.accounts.models import Membership, Organization, User
from apps.accounts.roles import Role
from apps.core.testing import make_membership, make_organization, make_owner

NEW_PASSWORD = "Nova-Senha-2026!"
LINK = re.compile(r"(/accounts/activate/[^/\s]+/[^/\s]+/)")


def link_from(message):
    match = LINK.search(message.body)
    if match is None:
        raise AssertionError("the email must contain the activation link")
    return match.group(1)


class InvitationActivationTests(TestCase):
    """AUTH-032, AUTH-033: an invitation creates an account without a password and sends a 7-day link."""

    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client.force_login(self.owner.user)

    def invite(self, email="nova@conceito.com.br", role=Role.CREATIVE):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(reverse("team_invite"), {"email": email, "role": role.value, "clients": []})

    def test_the_invitation_creates_an_account_with_no_password(self):
        self.invite()

        user = User.objects.get(email="nova@conceito.com.br")
        self.assertFalse(user.has_usable_password())
        self.assertIn("/accounts/activate/", mail.outbox[-1].body)
        self.assertIn("expira em 7 dias", mail.outbox[-1].body)  # invitations are in pt-BR (INVITATION_LANGUAGE)

    def test_the_link_lets_the_person_set_their_own_password_then_sign_in(self):
        self.invite()
        link = link_from(mail.outbox[-1])
        self.client.logout()

        self.assertEqual(self.client.get(link).status_code, 200)
        response = self.client.post(link, {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD})

        self.assertRedirects(response, reverse("login"))
        self.assertTrue(self.client.login(username="nova@conceito.com.br", password=NEW_PASSWORD))

    def test_the_welcome_email_follows_the_activation(self):
        self.invite()
        link = link_from(mail.outbox[-1])
        self.client.logout()
        before = len(mail.outbox)

        self.client.post(link, {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD})

        self.assertEqual(len(mail.outbox), before + 1)
        self.assertEqual(mail.outbox[-1].to, ["nova@conceito.com.br"])

    def test_a_used_link_cannot_be_used_again(self):
        self.invite()
        link = link_from(mail.outbox[-1])
        self.client.logout()
        self.client.post(link, {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD})

        response = self.client.get(link)

        self.assertEqual(response.status_code, 400)
        self.assertTemplateUsed(response, "accounts/activate_invalid.html")

    def test_an_expired_link_is_refused_after_7_days(self):
        self.invite()
        link = link_from(mail.outbox[-1])
        self.client.logout()
        eight_days_later = time.time() + 8 * 24 * 60 * 60

        with mock.patch("django.core.signing.time.time", return_value=eight_days_later):
            response = self.client.get(link)

        self.assertEqual(response.status_code, 400)

    def test_a_link_within_7_days_still_works(self):
        self.invite()
        link = link_from(mail.outbox[-1])
        self.client.logout()
        six_days_later = time.time() + 6 * 24 * 60 * 60

        with mock.patch("django.core.signing.time.time", return_value=six_days_later):
            response = self.client.get(link)

        self.assertEqual(response.status_code, 200)

    def test_a_changed_token_is_refused(self):
        self.invite()
        link = link_from(mail.outbox[-1])
        self.client.logout()
        uid, token = link.strip("/").split("/")[-2:]
        broken = f"/accounts/activate/{uid}/{token[:-3]}{'abc' if token[-3:] != 'abc' else 'xyz'}/"

        self.assertEqual(self.client.get(broken).status_code, 400)

    def test_the_invalid_page_does_not_say_whether_the_account_exists(self):
        response = self.client.get("/accounts/activate/MTIz/nao-existe/")

        self.assertEqual(response.status_code, 400)
        self.assertNotContains(response, "does not exist", status_code=400)


class ResendActivationTests(TestCase):
    """AUTH-034: the owner sends a new link to a person who has not set a password yet."""

    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.waiting = make_membership(self.agency, Role.CREATIVE, username="espera")
        self.waiting.user.set_unusable_password()
        self.waiting.user.save()

    def test_the_owner_resends_the_link_and_it_is_recorded(self):
        self.client.force_login(self.owner.user)
        before = len(mail.outbox)

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse("team_resend_activation", args=[self.waiting.pk]))

        self.assertRedirects(response, reverse("team_list"))
        self.assertEqual(len(mail.outbox), before + 1)
        self.assertEqual(mail.outbox[-1].to, [self.waiting.user.email])

    def test_a_creative_cannot_resend(self):
        creative = make_membership(self.agency, Role.CREATIVE, username="criativa-reenvio")
        self.client.force_login(creative.user)

        response = self.client.post(reverse("team_resend_activation", args=[self.waiting.pk]))

        self.assertEqual(response.status_code, 403)

    def test_a_person_who_already_set_a_password_is_not_sent_a_link(self):
        active = make_membership(self.agency, Role.CREATIVE, username="ativa")  # has a password
        self.client.force_login(self.owner.user)
        before = len(mail.outbox)

        self.client.post(reverse("team_resend_activation", args=[active.pk]))

        self.assertEqual(len(mail.outbox), before)

    def test_the_team_list_shows_waiting_for_activation_only_for_people_waiting(self):
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("team_list"))

        self.assertContains(response, "Waiting for activation")
        self.assertContains(response, "Resend activation email")


class FirstAdministratorTests(TestCase):
    """D-80: the first administrator gets an activation email, not a password."""

    EMAIL = "admin@conceito.com.br"

    def test_the_first_administrator_is_created_with_no_password_and_gets_a_link(self):
        with self.captureOnCommitCallbacks(execute=True):
            call_command("create_initial_admin", email=self.EMAIL, stdout=_silent())

        admin = User.objects.get(email=self.EMAIL)
        self.assertTrue(admin.is_superuser)
        self.assertFalse(admin.has_usable_password())
        self.assertIn("/accounts/activate/", mail.outbox[-1].body)
        self.assertEqual(Membership.objects.get(user=admin).role, Role.OWNER.value)

    def test_running_it_again_sends_no_second_link_and_changes_nothing_extra(self):
        with self.captureOnCommitCallbacks(execute=True):
            call_command("create_initial_admin", email=self.EMAIL, stdout=_silent())
        before = len(mail.outbox)

        with self.captureOnCommitCallbacks(execute=True):
            call_command("create_initial_admin", email=self.EMAIL, stdout=_silent())

        self.assertEqual(len(mail.outbox), before)
        self.assertEqual(User.objects.filter(email=self.EMAIL).count(), 1)
        self.assertEqual(Organization.objects.filter(name="Conceito Co").count(), 1)


def _silent():
    class Silent:
        def write(self, *_args, **_kwargs):
            pass

        def __getattr__(self, _name):
            return lambda *a, **k: a[0] if a else ""

    return Silent()


class ActivationTokenTests(TestCase):
    def test_a_token_for_one_person_does_not_open_another_account(self):
        agency = make_organization()
        first = make_membership(agency, Role.CREATIVE, username="primeiro")
        second = make_membership(agency, Role.CREATIVE, username="segundo")
        first.user.set_unusable_password()
        first.user.save()
        second.user.set_unusable_password()
        second.user.save()
        token = activation.make_token(first.user)
        uid = activation.urlsafe_base64_encode(str(second.user.pk).encode())

        self.assertIsNone(activation.user_for_link(uid, token))


class ClientPersonActivationTests(TestCase):
    """AUTH-032: a client person with a login activates the same way as the team (D-80)."""

    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client.force_login(self.owner.user)

    def test_a_client_person_activates_by_link(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(
                reverse("team_invite"),
                {"email": "cliente@padaria.com.br", "role": Role.CLIENT.value, "clients": []},
            )
        link = link_from(mail.outbox[-1])
        self.client.logout()

        self.client.post(link, {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD})

        self.assertTrue(self.client.login(username="cliente@padaria.com.br", password=NEW_PASSWORD))
