"""The account page: name, email, password and two-step sign-in in one place (AUTH-004)."""

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization

PASSWORD = "senha-de-teste-123"


class AccountProfileTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.membership = make_membership(self.agency, Role.CREATIVE, username="ana")
        self.user = self.membership.user
        self.user.set_password(PASSWORD)
        self.user.save()
        self.client.force_login(self.user)

    def test_the_account_page_offers_name_email_password_and_two_step_sign_in(self):
        response = self.client.get(reverse("account"))

        self.assertContains(response, 'name="first_name"')
        self.assertContains(response, 'name="last_name"')
        self.assertContains(response, 'name="email"')
        self.assertContains(response, 'name="old_password"')
        self.assertContains(response, "Two-step sign-in")

    def test_the_name_can_be_changed_without_the_password(self):
        self.client.post(reverse("account"), {
            "section": "profile", "first_name": "Ana", "last_name": "Souza", "email": self.user.email,
        })

        self.user.refresh_from_db()
        self.assertEqual((self.user.first_name, self.user.last_name), ("Ana", "Souza"))

    def test_changing_the_email_needs_the_current_password(self):
        original_email = self.user.email
        response = self.client.post(reverse("account"), {
            "section": "profile", "first_name": "", "last_name": "", "email": "nova@example.com",
            "current_password": "errada",
        })

        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, original_email)

    def test_changing_the_email_with_the_password_saves_it_lowercased(self):
        self.client.post(reverse("account"), {
            "section": "profile", "first_name": "", "last_name": "", "email": "Nova@Example.com",
            "current_password": PASSWORD,
        })

        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "nova@example.com")

    def test_an_email_used_by_another_account_is_refused(self):
        make_membership(self.agency, Role.CREATIVE, username="bruno")
        other = User.objects.get(username="bruno")

        response = self.client.post(reverse("account"), {
            "section": "profile", "first_name": "", "last_name": "", "email": other.email,
            "current_password": PASSWORD,
        })

        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertNotEqual(self.user.email, other.email)

    def test_the_password_changes_with_the_old_one_and_the_session_stays_open(self):
        response = self.client.post(reverse("account"), {
            "section": "password",
            "old_password": PASSWORD,
            "new_password1": "Nova-senha-2026!",
            "new_password2": "Nova-senha-2026!",
        })

        self.assertRedirects(response, reverse("account"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Nova-senha-2026!"))
        self.assertEqual(self.client.get(reverse("account")).status_code, 200)

    def test_a_wrong_old_password_does_not_change_the_password(self):
        response = self.client.post(reverse("account"), {
            "section": "password",
            "old_password": "errada",
            "new_password1": "Nova-senha-2026!",
            "new_password2": "Nova-senha-2026!",
        })

        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))


class TeamMemberEditTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_membership(self.agency, Role.OWNER, username="dona")
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="rui")
        self.padaria = Client.objects.create(organization=self.agency, name="Padaria")
        self.loja = Client.objects.create(organization=self.agency, name="Loja")
        self.arquivada = Client.objects.create(
            organization=self.agency, name="Antiga", archived_at=timezone.now()
        )
        ClientAccess.objects.create(organization=self.agency, client=self.padaria, membership=self.manager)
        self.client.force_login(self.owner.user)

    def edit(self, **data):
        payload = {"role": Role.ACCOUNT_MANAGER.value, "crm_access": "", "clients": []}
        payload.update(data)
        return self.client.post(reverse("team_edit", args=[self.manager.pk]), payload)

    def visible(self):
        return set(
            ClientAccess.objects.filter(membership=self.manager).values_list("client__name", flat=True)
        )

    def test_the_owner_can_add_and_remove_clients_for_a_person(self):
        self.edit(clients=[self.loja.pk])

        self.assertEqual(self.visible(), {"Loja"})

    # AUTH-027: the owner changes role and CRM access; each change is audited.
    def test_the_owner_can_change_the_role_and_the_crm_access(self):
        self.edit(role=Role.CREATIVE.value, crm_access="")

        self.manager.refresh_from_db()
        self.assertEqual(self.manager.role, Role.CREATIVE)

    def test_archived_clients_are_not_granted_or_removed_by_this_form(self):
        ClientAccess.objects.create(organization=self.agency, client=self.arquivada, membership=self.manager)
        self.edit(clients=[self.loja.pk])

        self.assertTrue(ClientAccess.objects.filter(membership=self.manager, client=self.arquivada).exists())

    def test_the_change_is_audited_with_what_moved(self):
        self.edit(clients=[self.loja.pk])

        event = AuditEvent.objects.get(action="member.updated")
        self.assertEqual(event.metadata["clients_added"], [str(self.loja.pk)])
        self.assertEqual(event.metadata["clients_removed"], [str(self.padaria.pk)])

    # AUTH-027: the owner cannot change their own role.
    def test_an_owner_cannot_change_their_own_role(self):
        self.client.post(reverse("team_edit", args=[self.owner.pk]), {"role": Role.CREATIVE.value, "clients": []})

        self.owner.refresh_from_db()
        self.assertEqual(self.owner.role, Role.OWNER)

    def test_a_manager_cannot_edit_the_team(self):
        self.client.force_login(self.manager.user)

        self.assertEqual(self.client.get(reverse("team_edit", args=[self.manager.pk])).status_code, 403)

    def test_a_person_of_another_organization_is_not_found(self):
        outsider = make_membership(make_organization("Outra"), Role.OWNER, username="zed")
        self.client.force_login(outsider.user)

        self.assertEqual(self.client.get(reverse("team_edit", args=[self.manager.pk])).status_code, 404)


class AccountFormGatesTests(TestCase):
    """Only the parts the person needs are open: the current password (AUTH-025) and the password form."""

    def setUp(self):
        self.agency = make_organization()
        self.membership = make_membership(self.agency, Role.CREATIVE, username="bia")
        self.user = self.membership.user
        self.user.set_password(PASSWORD)
        self.user.save()
        self.client.force_login(self.user)

    def test_the_current_password_field_is_hidden_when_the_email_is_not_changing(self):
        response = self.client.get(reverse("account"))

        self.assertContains(response, 'name="current_password"')
        self.assertContains(response, "data-gated-field hidden")

    def test_the_current_password_field_is_shown_when_the_email_is_changing(self):
        response = self.client.post(reverse("account"), {
            "section": "profile", "first_name": "", "last_name": "", "email": "nova@example.com",
        })

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "data-gated-field>", status_code=400)
        self.assertNotContains(response, "data-gated-field hidden", status_code=400)
        self.assertContains(response, "Enter your current password to change your email.", status_code=400)

    def test_the_password_form_is_closed_by_default(self):
        response = self.client.get(reverse("account"))

        self.assertContains(response, '<details class="card account-disclosure" id="password">')

    def test_the_password_form_opens_when_it_has_errors(self):
        response = self.client.post(reverse("account"), {
            "section": "password", "old_password": "errada", "new_password1": "x", "new_password2": "y",
        })

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, 'id="password" open', status_code=400)

    def test_the_password_change_asks_for_the_current_password(self):
        response = self.client.get(reverse("account"))

        self.assertContains(response, 'name="old_password"')
        self.assertContains(response, "Current password")
        self.assertNotContains(response, "Old password")
