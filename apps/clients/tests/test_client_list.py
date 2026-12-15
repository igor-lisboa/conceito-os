"""Client list: counters, one search box, All / Active / Inactive chips, cards, client wall.

(DLV-020, CLI-009, CLI-013)
"""

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.clients import services
from apps.clients.models import Client, ClientAccess
from apps.core.testing import make_membership, make_organization, make_owner


class ClientListTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.owner.user.set_password("senha-de-teste-123")
        self.owner.user.save()
        self.padaria = Client.objects.create(
            organization=self.agency, name="Padaria Pão Quente", contact_name="Marta Souza", niche="Alimentação"
        )
        self.clinica = Client.objects.create(
            organization=self.agency, name="Clínica Sorriso", contact_name="Dr. Lucas", niche="Saúde"
        )
        self.loja = Client.objects.create(
            organization=self.agency, name="Loja Antiga", archived_at=timezone.now(), niche="Moda"
        )
        self.client.force_login(self.owner.user)

    def get_list(self, **params):
        return self.client.get(reverse("client_list"), params)

    def test_counters_show_total_active_and_inactive(self):
        response = self.get_list()

        self.assertEqual(response.context["counts"], {"total": 3, "active": 2, "inactive": 1})

    def test_inactive_chip_shows_only_archived_clients(self):
        response = self.get_list(status="inactive")

        self.assertEqual(list(response.context["clients"]), [self.loja])

    def test_active_chip_hides_archived_clients(self):
        response = self.get_list(status="active")

        self.assertNotIn(self.loja, list(response.context["clients"]))
        self.assertEqual(len(response.context["clients"]), 2)

    def test_search_matches_the_client_name(self):
        response = self.get_list(q="pão quente")

        self.assertEqual(list(response.context["clients"]), [self.padaria])

    def test_search_matches_the_contact_person(self):
        response = self.get_list(q="Lucas")

        self.assertEqual(list(response.context["clients"]), [self.clinica])

    def test_search_matches_the_niche(self):
        response = self.get_list(q="Saúde")

        self.assertEqual(list(response.context["clients"]), [self.clinica])

    def test_a_search_with_no_match_says_so_and_offers_clear_filters(self):
        response = self.get_list(q="nada disso")

        self.assertContains(response, "No clients match these filters.")
        self.assertContains(response, "Clear filters")

    def test_without_filters_there_is_no_clear_filters_link(self):
        response = self.get_list()

        self.assertNotContains(response, "Clear filters")

    def test_a_logo_link_shows_an_image_with_alt_text(self):
        self.padaria.logo_url = "https://exemplo.com/logo.png"
        self.padaria.save()

        response = self.get_list()

        self.assertContains(response, 'src="https://exemplo.com/logo.png"')
        self.assertContains(response, 'alt="Logo of Padaria Pão Quente"')

    def test_other_companies_clients_are_never_counted(self):
        other = make_organization("Outra agência")
        Client.objects.create(organization=other, name="Cliente alheio")

        response = self.get_list()

        self.assertEqual(response.context["counts"]["total"], 3)

    def test_an_invalid_status_falls_back_to_all(self):
        response = self.get_list(status="qualquer")

        self.assertEqual(response.context["status"], "all")
        self.assertEqual(len(response.context["clients"]), 3)  # "All" includes inactive clients


class ClientWallOnListTests(TestCase):
    """SEC-017: a person sees only the clients they were granted, in the list and in the counters."""

    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.granted = Client.objects.create(organization=self.agency, name="Visível")
        self.hidden = Client.objects.create(organization=self.agency, name="Oculto")
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa-lista")
        self.creative.user.set_password("senha-de-teste-123")
        self.creative.user.save()
        ClientAccess.objects.create(organization=self.agency, client=self.granted, membership=self.creative)
        self.client.force_login(self.creative.user)

    def test_only_granted_clients_are_listed_and_counted(self):
        response = self.client.get(reverse("client_list"))

        self.assertEqual(list(response.context["clients"]), [self.granted])
        self.assertEqual(response.context["counts"]["total"], 1)
        self.assertNotContains(response, "Oculto")

    def test_searching_cannot_reveal_a_hidden_client(self):
        response = self.client.get(reverse("client_list"), {"q": "Oculto"})

        self.assertEqual(list(response.context["clients"]), [])


class ClientGeneralFieldsTests(TestCase):
    def test_contact_niche_phone_and_logo_are_saved_and_trimmed(self):
        agency = make_organization()
        owner = make_owner(agency)

        client = services.create_client(
            owner,
            name="Mercearia",
            contact_name="  Ana  ",
            phone="+55 21 99999-0000",
            niche="Varejo",
            logo_url="https://exemplo.com/m.png",
        )

        client.refresh_from_db()
        self.assertEqual(client.contact_name, "Ana")
        self.assertEqual(client.niche, "Varejo")
        self.assertEqual(client.logo_url, "https://exemplo.com/m.png")
