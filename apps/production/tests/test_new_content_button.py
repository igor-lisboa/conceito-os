"""The New content button is shown only to people who may create a post (CAL-004, PRO-046, D-124 UI rework).

A freelancer who cannot create a post sees no button that leads to 'Acesso negado'. The server still refuses
the create page for them. Found by the UI flow test of 2026-12-23 (finding 4).
"""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.permissions import Capability, has_capability
from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.testing import make_membership, make_organization, make_owner

CREATE_URL = reverse("content_create")


class NewContentButtonTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.freelancer = make_membership(self.agency, Role.FREELANCER, username="freela-botao")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.freelancer)

    def pages(self):
        return [reverse("content_list"), reverse("content_board")]

    def test_the_owner_sees_the_button_on_the_list_and_the_board(self):
        self.client.force_login(self.owner.user)

        for url in self.pages():
            with self.subTest(url=url):
                self.assertContains(self.client.get(url), f'href="{CREATE_URL}"')

    def test_a_freelancer_without_create_rights_sees_no_button(self):
        self.assertFalse(has_capability(self.freelancer, Capability.CREATE_CONTENT))
        self.client.force_login(self.freelancer.user)

        for url in self.pages():
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, f'href="{CREATE_URL}"')

    def test_the_server_still_refuses_the_create_page_to_a_freelancer(self):
        self.client.force_login(self.freelancer.user)

        self.assertEqual(self.client.get(CREATE_URL).status_code, 403)
