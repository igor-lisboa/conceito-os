"""Focus mode: the whole platform on one client (NAV-026, D-173)."""

import datetime as dt

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.models import ContentItem

SELECTOR = "focus-switcher"
BAR = 'class="focus-bar"'


class FocusModeTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.shop = Client.objects.create(organization=self.agency, name="Loja")
        for client in (self.bakery, self.shop):
            ContentItem.objects.create(
                organization=self.agency, client=client, title=f"Post da {client.name}", content_format="static",
                state="planned", planned_for=timezone.now() + dt.timedelta(minutes=1),
            )
        self.client.force_login(self.owner.user)

    def focus(self, client, next_url="", **extra):
        return self.client.post(reverse("focus_start"), {"client": client.pk, "next": next_url}, **extra)

    def member(self, *clients, role=Role.ACCOUNT_MANAGER, username="gestora"):
        member = make_membership(self.agency, role, username=username)
        for client in clients:
            ClientAccess.objects.create(organization=self.agency, client=client, membership=member)
        return member

    # NAV-011
    def test_every_page_with_a_client_filter_opens_on_the_focus_client(self):
        self.focus(self.bakery)

        for name in ("home", "client_list", "content_list", "content_board", "content_calendar", "team_approvals",
                     "boosts_list", "report", "onboarding", "brand_xray", "audit_log"):
            response = self.client.get(reverse(name))
            self.assertRedirects(response, f"{reverse(name)}?client={self.bakery.pk}", msg_prefix=name)
            page = self.client.get(response.url)
            self.assertContains(page, BAR, msg_prefix=name)
            self.assertNotContains(page, "Post da Loja", msg_prefix=name)

    def test_the_other_filters_of_the_address_are_kept(self):
        self.focus(self.bakery)

        response = self.client.get(reverse("content_list"), {"state": "planned"})

        self.assertIn("state=planned", response.url)
        self.assertIn(f"client={self.bakery.pk}", response.url)

    def test_another_client_in_the_address_gives_way_and_the_page_says_why(self):
        self.focus(self.bakery)

        response = self.client.get(reverse("content_list"), {"client": self.shop.pk}, follow=True)

        self.assertContains(response, "Focus mode is on, so this page shows only Padaria.")
        self.assertNotContains(response, "Post da Loja")

    def test_leaving_focus_mode_keeps_the_filters_of_the_page(self):
        self.focus(self.bakery)
        page = f"{reverse('content_list')}?state=planned&client={self.bakery.pk}"

        response = self.client.post(reverse("focus_leave"), {"next": page}, follow=True)

        self.assertEqual(response.redirect_chain, [(page, 302)])
        self.assertNotContains(response, BAR)
        self.assertContains(response, "Post da Padaria")
        self.assertNotContains(response, "Post da Loja")

    def test_a_filtered_page_names_the_filters_in_use(self):
        """NAV-027: the filters show by name, outside the folded panel; an unfiltered page shows none."""
        for name in ("content_list", "content_board", "team_approvals"):
            filtered = self.client.get(reverse(name), {"client": self.bakery.pk})
            self.assertContains(filtered, "<strong>Padaria</strong>", msg_prefix=name)
            self.assertNotContains(self.client.get(reverse(name)), 'class="filter-in-use"', msg_prefix=name)

    def test_the_home_page_left_on_one_client_says_so_and_offers_all_of_them(self):
        url = f"{reverse('home')}?client={self.bakery.pk}"

        self.assertContains(self.client.get(url), "Showing only Padaria.")
        self.assertContains(self.client.get(reverse("home")), "Post da Loja")

    def test_changing_the_client_opens_the_same_page_on_the_new_one(self):
        self.focus(self.bakery)
        page = f"{reverse('content_list')}?state=planned&client={self.bakery.pk}"

        response = self.client.post(reverse("focus_start"), {"client": self.shop.pk, "next": page}, follow=True)

        self.assertContains(response, "Post da Loja")
        self.assertNotContains(response, "Post da Padaria")

    def test_new_item_forms_come_with_the_client_filled_in(self):
        self.focus(self.bakery)

        for name, field in (("content_create", "client"), ("task_create", "client"), ("boosts_create", "client_pk"),
                            ("metric_entry", "client")):
            form = self.client.get(reverse(name)).context["form"]
            self.assertEqual(str(form[field].value()), str(self.bakery.pk), name)

    def test_records_of_other_clients_still_open(self):
        self.focus(self.bakery)

        self.assertEqual(self.client.get(reverse("client_detail", args=[self.shop.pk])).status_code, 200)

    def test_the_agencys_own_tasks_are_still_reachable(self):
        self.focus(self.bakery)

        self.assertEqual(self.client.get(reverse("content_calendar"), {"client": "agency"}).status_code, 200)

    def test_a_person_with_one_client_is_on_it_and_gets_no_selector(self):
        self.client.force_login(self.member(self.bakery).user)

        for name in ("home", "content_calendar", "onboarding", "report"):
            page = self.client.get(reverse(name))
            self.assertEqual(page.status_code, 200)
            self.assertNotContains(page, SELECTOR)
            self.assertNotContains(page, BAR)
        self.assertEqual(self.client.get(reverse("content_calendar")).context["chosen_client"], self.bakery)
        self.assertEqual(self.client.get(reverse("report")).context["client"], self.bakery)

    def test_the_selector_lists_only_the_clients_the_person_sees(self):
        secret = Client.objects.create(organization=self.agency, name="Clínica secreta")
        self.client.force_login(self.member(self.bakery, self.shop).user)

        page = self.client.get(reverse("client_list"))

        self.assertContains(page, SELECTOR)
        self.assertNotContains(page, "Clínica secreta")
        self.assertEqual(self.focus(secret).status_code, 404)

    def test_a_client_of_another_agency_or_a_wrong_id_is_not_found(self):
        foreign = Client.objects.create(organization=make_organization("Outra"), name="De fora")

        self.assertEqual(self.focus(foreign).status_code, 404)
        self.assertEqual(self.client.post(reverse("focus_start"), {"client": "x"}).status_code, 404)

    def test_losing_access_to_the_client_ends_focus_mode(self):
        member = self.member(self.bakery, self.shop, Client.objects.create(organization=self.agency, name="Bar"))
        self.client.force_login(member.user)
        self.focus(self.bakery)

        ClientAccess.objects.get(client=self.bakery, membership=member).delete()

        page = self.client.get(reverse("content_list"))
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, BAR)

    def test_an_end_client_has_no_focus_mode(self):
        self.client.force_login(self.member(self.bakery, self.shop, role=Role.CLIENT, username="cliente").user)

        self.assertNotContains(self.client.get(reverse("portal_list")), SELECTOR)
        self.assertEqual(self.focus(self.bakery).status_code, 403)

    def test_it_never_sends_the_person_to_another_site(self):
        self.assertRedirects(self.focus(self.bakery, "https://example.com/x"), reverse("home"),
                             fetch_redirect_response=False)
