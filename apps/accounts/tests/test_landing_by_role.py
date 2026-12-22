"""After activation, a person signs in and lands on the dashboard, or on the portal when they are a client (AUTH-005).

Accepting an invitation means activating the account by the email link (AUTH-032, D-80). The link itself
returns to sign-in; the landing page is decided after sign-in, by the role.
"""

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.accounts.tests.test_activation import NEW_PASSWORD, link_from
from apps.core.testing import make_membership, make_organization, make_owner


# AUTH-005: after activation and sign-in, a team member lands on the dashboard and a client person on the portal.
class LandingByRoleTests(TestCase):
    def setUp(self):
        self.agency = make_organization("Agência Entrada")
        self.owner = make_owner(self.agency)
        self.client.force_login(self.owner.user)

    def invite_and_activate(self, email, role):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("team_invite"), {"email": email, "role": role.value, "clients": []})
        link = link_from(mail.outbox[-1])
        self.client.logout()
        self.client.post(link, {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD})

    def sign_in_and_follow(self, email):
        self.client.logout()
        response = self.client.post(reverse("login"), {"username": email, "password": NEW_PASSWORD})
        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)
        return self.client.get(reverse("home"))

    def test_an_activated_team_member_lands_on_the_dashboard(self):
        self.invite_and_activate("equipe@conceito.com.br", Role.CREATIVE)

        landing = self.sign_in_and_follow("equipe@conceito.com.br")

        self.assertEqual(landing.status_code, 200)
        self.assertTemplateUsed(landing, "core/dashboard.html")

    def test_an_activated_client_person_lands_on_the_portal(self):
        self.invite_and_activate("cliente@padaria.com.br", Role.CLIENT)

        landing = self.sign_in_and_follow("cliente@padaria.com.br")

        self.assertRedirects(landing, reverse("portal_list"))

    def test_an_existing_client_person_is_sent_to_the_portal_not_the_dashboard(self):
        person = make_membership(self.agency, Role.CLIENT, username="cliente-existente")
        person.user.set_password(NEW_PASSWORD)
        person.user.save()

        landing = self.sign_in_and_follow(person.user.email)

        self.assertRedirects(landing, reverse("portal_list"))
