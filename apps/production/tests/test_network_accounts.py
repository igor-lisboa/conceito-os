"""Where a post is published: the accounts of its client on each network (PRO-061, D-186)."""

import datetime as dt

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess, ClientNetworkHandle
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.models import ContentItem


class NetworkAccountsTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client.force_login(self.owner.user)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria", client_approval_required=True)
        self.main = self.account("padaria")
        self.rio = self.account("padaria.rio")
        self.channel = self.account("padaria-tv", network="youtube")

    def account(self, handle, *, network="instagram", client=None, enabled=True):
        client = client or self.bakery
        return ClientNetworkHandle.objects.create(
            organization=client.organization, client=client, network=network, handle=handle, enabled=enabled
        )

    def data(self, **changes):
        when = timezone.localtime(timezone.now() + dt.timedelta(days=3))
        return {
            "client": self.bakery.pk, "title": "Pão novo", "planned_for": f"{when:%Y-%m-%dT%H:%M}",
            "networks": ["instagram"], "formats": ["instagram:static"], "assignees": [self.owner.user_id], **changes,
        }

    def create(self, **changes):
        response = self.client.post(reverse("content_create"), self.data(**changes))
        return response, ContentItem.objects.order_by("-created_at").first()

    def edit(self, item, **changes):
        data = self.data(tab="information", **changes)
        return self.client.post(reverse("content_edit", args=[item.pk]), data)

    def test_a_post_says_which_accounts_it_goes_to(self):
        _response, item = self.create(accounts=[self.main.pk, self.rio.pk])

        self.assertEqual(item.network_accounts, {"instagram": [str(self.main.pk), str(self.rio.pk)]})
        page = self.client.get(reverse("content_detail", args=[item.pk]))
        self.assertContains(page, "Instagram: @padaria, @padaria.rio")

    def test_with_several_accounts_someone_must_choose(self):
        response, item = self.create()

        self.assertContains(response, "Choose the account to publish on: Instagram.")
        self.assertIsNone(item)

    def test_the_only_account_of_a_network_is_chosen_by_itself(self):
        _response, item = self.create(networks=["youtube"], formats=["youtube:shorts"])

        self.assertEqual(item.network_accounts, {"youtube": [str(self.channel.pk)]})

    def test_a_client_with_no_account_on_the_network_can_still_have_the_post(self):
        _response, item = self.create(networks=["facebook"], formats=["facebook:static"])

        self.assertEqual(item.network_accounts, {})
        self.assertContains(self.client.get(reverse("content_detail", args=[item.pk])), "<dt>Publish on</dt>")

    def test_an_account_of_another_client_or_agency_is_refused(self):
        shop = Client.objects.create(organization=self.agency, name="Loja")
        abroad = Client.objects.create(organization=make_organization("Outra"), name="De fora")
        for foreign in (self.account("loja", client=shop), self.account("fora", client=abroad)):
            response, item = self.create(accounts=[foreign.pk])
            self.assertEqual(response.status_code, 200)
            self.assertIsNone(item, foreign.handle)

    def test_the_form_never_lists_accounts_of_a_client_the_person_cannot_see(self):
        secret = Client.objects.create(organization=self.agency, name="Secreta")
        self.account("conta-secreta", client=secret)
        creative = make_membership(self.agency, Role.CREATIVE, username="cria-contas")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=creative)
        self.client.force_login(creative.user)

        page = self.client.get(reverse("content_create"))

        self.assertContains(page, "@padaria.rio")
        self.assertNotContains(page, "conta-secreta")

    def test_changing_the_account_makes_a_new_version_that_keeps_the_old_choice(self):
        _response, item = self.create(accounts=[self.main.pk])

        self.edit(item, accounts=[self.rio.pk])

        versions = list(item.versions.order_by("number"))
        self.assertEqual([v.accounts_display for v in versions], ["Instagram: @padaria", "Instagram: @padaria.rio"])
        compared = self.client.get(reverse("content_compare", args=[item.pk]))
        self.assertContains(compared, "Instagram: @padaria.rio")

    def test_saving_only_internal_fields_makes_no_version(self):
        _response, item = self.create(accounts=[self.main.pk, self.rio.pk])

        self.edit(item, accounts=[self.rio.pk, self.main.pk], card_text="Só interno")

        self.assertEqual(item.versions.count(), 1)

    def test_an_old_post_with_no_account_can_be_saved_without_choosing(self):
        _response, item = self.create(accounts=[self.main.pk])
        ContentItem.objects.filter(pk=item.pk).update(network_accounts={})

        self.edit(item, card_text="Só interno")

        item.refresh_from_db()
        self.assertEqual((item.card_text, item.network_accounts, item.versions.count()), ("Só interno", {}, 1))

    def test_an_account_that_came_off_the_client_stays_on_its_posts(self):
        _response, item = self.create(accounts=[self.rio.pk])
        ClientNetworkHandle.objects.filter(pk=self.rio.pk).update(enabled=False)

        self.edit(item, accounts=[self.rio.pk], title="Pão novo 2")
        item.refresh_from_db()
        self.assertEqual((item.title, item.accounts_display), ("Pão novo 2", "Instagram: @padaria.rio"))

        response, newest = self.create(title="Outro", accounts=[self.rio.pk])
        self.assertEqual((response.status_code, newest.pk), (200, item.pk))  # nothing new may go there

    def test_a_copy_goes_to_the_same_accounts(self):
        _response, item = self.create(accounts=[self.rio.pk])

        self.client.post(reverse("content_duplicate", args=[item.pk]))

        copy = ContentItem.objects.exclude(pk=item.pk).get()
        self.assertEqual(copy.network_accounts, item.network_accounts)

    def test_renaming_an_account_does_not_change_what_an_old_version_says(self):
        """DAT-022: the post follows the new name; the version keeps the name the client saw."""
        _response, item = self.create(accounts=[self.main.pk])
        ClientNetworkHandle.objects.filter(pk=self.main.pk).update(handle="outra.marca")

        item = ContentItem.objects.get(pk=item.pk)
        self.assertEqual(item.accounts_display, "Instagram: @outra.marca")
        self.assertEqual(item.versions.get().accounts_display, "Instagram: @padaria")

    def test_a_freelancer_does_not_see_the_accounts_in_the_client_list(self):
        """CLI-027, D-187."""
        freelancer = make_membership(self.agency, Role.FREELANCER, username="freela-contas")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=freelancer)
        self.assertContains(self.client.get(reverse("client_list")), "client-network")
        self.client.force_login(freelancer.user)
        page = self.client.get(reverse("client_list"))
        self.assertContains(page, "Padaria")
        self.assertNotContains(page, "client-network")

    def test_the_board_costs_the_same_queries_with_more_cards_and_clients(self):
        def board():
            with CaptureQueriesContext(connection) as queries:
                self.client.get(reverse("content_board"))
            return len(queries)

        self.create(accounts=[self.main.pk])
        board()  # the first visit makes the columns
        before = board()
        for number in range(4):
            shop = Client.objects.create(organization=self.agency, name=f"Loja {number}")
            self.create(client=shop.pk, networks=["facebook"], formats=["facebook:static"])
        self.assertEqual(ContentItem.objects.count(), 5)
        self.assertEqual(board(), before)
