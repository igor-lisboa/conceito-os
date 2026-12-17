"""Several accounts in two companies at once: who sees what, and what a guessed ID gives (SEC-017, PRM).

Accounts built here:
  Company A: owner, account manager (Ana, has the bakery), creative (has no client), end-client person (bakery).
  Company B: owner, end-client person (clinic).
Each test logs in as one account and checks what it can see. Nothing is shared between the two companies.
"""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.actors import actor_for
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.composition import build_content_service
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.domain.states import ContentState
from apps.production.models import ContentItem
from apps.production.tests.post_data import PLANNED_FOR


class MultiAccountScenarioTests(TestCase):
    def setUp(self):
        self.company_a = make_organization("Empresa A")
        self.company_b = make_organization("Empresa B")
        self.owner_a = make_owner(self.company_a)
        self.manager_a = make_membership(self.company_a, Role.ACCOUNT_MANAGER, username="ana")
        self.creative_a = make_membership(self.company_a, Role.CREATIVE, username="bia")
        self.client_a = make_membership(self.company_a, Role.CLIENT, username="padeiro")
        self.owner_b = make_owner(self.company_b)
        self.client_b = make_membership(self.company_b, Role.CLIENT, username="medica")

        self.bakery = Client.objects.create(organization=self.company_a, name="Padaria Pão Quente")
        self.clinic = Client.objects.create(organization=self.company_b, name="Clínica Sorriso")
        self.clinic_only_b = Client.objects.create(organization=self.company_b, name="Oficina do Motor")
        ClientAccess.objects.create(organization=self.company_a, client=self.bakery, membership=self.manager_a)
        ClientAccess.objects.create(organization=self.company_a, client=self.bakery, membership=self.client_a)
        ClientAccess.objects.create(organization=self.company_b, client=self.clinic, membership=self.client_b)

        self.bakery_piece = self.piece(self.company_a, self.owner_a, self.bakery, "Pão do dia")
        self.clinic_piece = self.piece(self.company_b, self.owner_b, self.clinic, "Clareamento")
        # Pieces the client may see are the ones waiting for client review (the portal lists those).
        ContentItem.objects.filter(pk=self.bakery_piece.pk).update(state=ContentState.CLIENT_REVIEW.value)

    def piece(self, company, member, client, title):
        content_id = build_content_service().create(
            actor_for(member),
            client_id=client.pk,
            networks=["instagram"],
            assignee_ids=[member.user_id],
            planned_for=PLANNED_FOR,
            title=title,
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="texto"),
        )
        return ContentItem.objects.get(pk=content_id)

    def get(self, member, route, *args):
        self.client.force_login(member.user)
        return self.client.get(reverse(route, args=args))

    def test_owner_of_a_sees_only_company_a_clients(self):
        response = self.get(self.owner_a, "client_list")
        self.assertContains(response, "Padaria Pão Quente")
        self.assertNotContains(response, "Clínica Sorriso")
        self.assertNotContains(response, "Oficina do Motor")

    def test_account_manager_sees_only_the_clients_given_to_them(self):
        response = self.get(self.manager_a, "client_list")
        self.assertContains(response, "Padaria Pão Quente")
        self.assertNotContains(response, "Clínica Sorriso")

    def test_creative_without_a_client_sees_no_client(self):
        response = self.get(self.creative_a, "client_list")
        self.assertNotContains(response, "Padaria Pão Quente")
        self.assertNotContains(response, "Clínica Sorriso")

    def test_guessing_another_companys_piece_id_gives_not_found(self):
        self.assertEqual(self.get(self.owner_a, "content_detail", self.clinic_piece.pk).status_code, 404)
        self.assertEqual(self.get(self.owner_b, "content_detail", self.bakery_piece.pk).status_code, 404)

    def test_end_client_of_a_sees_their_own_piece_not_others(self):
        self.client.force_login(self.client_a.user)
        response = self.client.get(reverse("portal_list"))
        self.assertContains(response, "Pão do dia")
        self.assertNotContains(response, "Clareamento")

    def test_end_client_of_b_cannot_open_a_piece_of_a(self):
        response = self.get(self.client_b, "content_detail", self.bakery_piece.pk)
        self.assertIn(response.status_code, (403, 404))
        self.assertNotIn("Pão do dia", response.content.decode())

    def test_end_client_is_refused_internal_pages(self):
        for route in ("client_list", "content_list", "team_list", "audit_log"):
            with self.subTest(route=route):
                self.assertNotEqual(self.get(self.client_a, route).status_code, 200)
