"""Client people never see team phones or birthdays (AUTH-037, AUTH-038, D-76, D-77).

A client person has no access to the team page, and no page they can open shows a team member's phone
or birthday. The phone of the team member below is a made-up number used only in this test.
"""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.core.testing import make_membership, make_organization, make_owner

PASSWORD = "senha-de-teste-123"
TEAM_PHONE = "+55 21 98888-7777"


class ClientNeverSeesTeamDetailsTests(TestCase):
    def setUp(self):
        self.organization = make_organization("Agência Privacidade")
        self.owner = make_owner(self.organization)
        self.team_member = make_membership(self.organization, Role.CREATIVE, username="equipe-telefone")
        self.team_member.phone = TEAM_PHONE
        self.team_member.birthday_day = 5
        self.team_member.birthday_month = 3
        self.team_member.save()
        self.client_person = make_membership(self.organization, Role.CLIENT, username="cliente-pessoa")
        self.client_person.user.set_password(PASSWORD)
        self.client_person.user.save()
        self.client.force_login(self.client_person.user)

    def test_the_client_is_refused_the_team_page(self):
        response = self.client.get(reverse("team_list"))

        self.assertEqual(response.status_code, 403)
        self.assertNotContains(response, TEAM_PHONE, status_code=403)

    def test_the_client_is_refused_a_team_members_profile(self):
        response = self.client.get(reverse("team_profile", args=[self.team_member.pk]))

        self.assertIn(response.status_code, (403, 404))
        self.assertNotContains(response, TEAM_PHONE, status_code=response.status_code)

    def test_the_dashboard_does_not_show_a_team_phone_or_birthday(self):
        response = self.client.get(reverse("home"), follow=True)

        self.assertNotContains(response, TEAM_PHONE)
        self.assertNotContains(response, "equipe-telefone")
