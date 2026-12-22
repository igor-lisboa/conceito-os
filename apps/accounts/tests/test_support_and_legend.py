"""WhatsApp support button (D-66, AUTH-042) and the role legend on the team page (D-77, PRM-011)."""

from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.roles import Role
from apps.core.testing import make_membership, make_organization, make_owner

PASSWORD = "senha-de-teste-123"


# NAV-025: the WhatsApp button is for team users only, opens wa.me in a new tab with rel="noopener",
# and its number comes from settings. Its bottom-right placement is CSS and is not checked here.
class SupportButtonTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.creative = make_membership(self.agency, Role.CREATIVE, username="suporte-equipe")
        self.creative.user.set_password(PASSWORD)
        self.creative.user.save()
        self.client_person = make_membership(self.agency, Role.CLIENT, username="suporte-cliente")
        self.client_person.user.set_password(PASSWORD)
        self.client_person.user.save()

    @override_settings(SUPPORT_WHATSAPP_NUMBER="+55 (21) 99742-7343")
    def test_team_users_see_the_button_with_digits_only_in_a_new_tab(self):
        self.client.force_login(self.creative.user)

        response = self.client.get(reverse("account"))

        self.assertContains(response, 'href="https://wa.me/5521997427343"')
        self.assertContains(response, 'target="_blank"')
        self.assertContains(response, 'rel="noopener"')

    @override_settings(SUPPORT_WHATSAPP_NUMBER="5521997427343")
    def test_client_people_never_see_the_button(self):
        self.client.force_login(self.client_person.user)

        response = self.client.get(reverse("account"))

        self.assertNotContains(response, "wa.me/")

    @override_settings(SUPPORT_WHATSAPP_NUMBER="")
    def test_the_button_is_hidden_when_the_number_is_empty(self):
        self.client.force_login(self.creative.user)

        response = self.client.get(reverse("account"))

        self.assertNotContains(response, "wa.me/")

    @override_settings(SUPPORT_WHATSAPP_NUMBER="5521997427343")
    def test_the_button_is_not_on_the_public_sign_in_page(self):
        response = self.client.get(reverse("login"))

        self.assertNotContains(response, "wa.me/")


class RoleLegendTests(TestCase):
    # AUTH-041: the access screen shows a short legend, one line per role.
    def test_the_team_page_shows_one_line_per_role(self):
        agency = make_organization()
        owner = make_owner(agency)
        owner.user.set_password(PASSWORD)
        owner.user.save()
        self.client.force_login(owner.user)

        response = self.client.get(reverse("team_list"))

        self.assertContains(response, 'class="role-legend"')
        self.assertContains(response, "everything in the company, including finance, team and settings.")
        self.assertContains(response, "only the posts and tasks assigned to them.")
