"""Platform administrator company view (D-49, SEC-010, SEC-017, AUTH-029, AUTH-030).

A platform administrator opens one company at a time and sees and does everything in it at
owner level, without becoming a member. Owners cannot create companies. Owners can belong to
several companies. Opening and leaving a company are audited.
"""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Membership, Organization
from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.models import AuditEvent
from apps.core.testing import make_organization, make_owner

User = get_user_model()


class PlatformAdminCompanyViewTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("platform", email="platform@example.com", password="pw-test-123")
        self.company_a = make_organization("Empresa A")
        self.company_b = make_organization("Empresa B")
        self.owner_a = make_owner(self.company_a)
        self.client_a = Client.objects.create(organization=self.company_a, name="Cliente A")
        self.client_b = Client.objects.create(organization=self.company_b, name="Cliente B")
        self.client.force_login(self.admin)

    def open(self, organization):
        return self.client.post(reverse("organization_open", args=[organization.pk]))

    def test_the_administrator_lists_every_company(self):
        response = self.client.get(reverse("organization_list"))

        self.assertContains(response, "Empresa A")
        self.assertContains(response, "Empresa B")

    def test_without_an_open_company_the_administrator_starts_from_the_list(self):
        response = self.client.get(reverse("home"))

        self.assertRedirects(response, reverse("organization_list"))

    def test_opening_a_company_gives_owner_level_access_without_a_membership(self):
        memberships_before = Membership.objects.count()

        response = self.open(self.company_a)

        self.assertRedirects(response, reverse("home"))
        self.assertEqual(Membership.objects.count(), memberships_before)
        page = self.client.get(reverse("client_list"))
        self.assertContains(page, "Cliente A")
        self.assertContains(page, "Platform administrator view")
        self.assertContains(page, "You are viewing Empresa A as platform administrator.")

    def test_the_open_company_is_walled_off_from_the_others(self):
        self.open(self.company_a)

        page = self.client.get(reverse("client_list"))

        self.assertContains(page, "Cliente A")
        self.assertNotContains(page, "Cliente B")
        self.assertEqual(self.client.get(reverse("client_detail", args=[self.client_b.pk])).status_code, 404)

    def test_the_administrator_can_act_inside_the_open_company(self):
        self.open(self.company_a)

        response = self.client.post(reverse("client_create"), {
            "name": "Novo cliente", "email": "", "client_approval_required": "on",
            "approval_mode": "any", "approval_minimum": "0",
        })

        self.assertEqual(response.status_code, 302)
        created = Client.objects.get(name="Novo cliente")
        self.assertEqual(created.organization, self.company_a)
        self.assertFalse(ClientAccess.objects.filter(client=created).exists())

    def test_each_opening_and_leaving_is_audited_with_the_administrator_as_actor(self):
        self.open(self.company_a)
        self.client.post(reverse("organization_close"))

        opened = AuditEvent.objects.get(action="organization.admin_view_opened")
        closed = AuditEvent.objects.get(action="organization.admin_view_closed")
        self.assertEqual(opened.actor, self.admin)
        self.assertEqual(opened.organization, self.company_a)
        self.assertEqual(closed.organization, self.company_a)

    def test_leaving_the_company_returns_to_the_list(self):
        self.open(self.company_a)

        response = self.client.post(reverse("organization_close"))

        self.assertRedirects(response, reverse("organization_list"))
        self.assertEqual(self.client.get(reverse("home")).status_code, 302)

    def test_only_one_company_is_open_at_a_time(self):
        self.open(self.company_a)
        self.open(self.company_b)

        page = self.client.get(reverse("client_list"))

        self.assertContains(page, "Cliente B")
        self.assertNotContains(page, "Cliente A")

    def test_an_unknown_company_cannot_be_opened(self):
        response = self.client.post(reverse("organization_open", args=["00000000-0000-0000-0000-000000000000"]))

        self.assertEqual(response.status_code, 404)

    def test_the_administrator_never_becomes_a_member(self):
        self.open(self.company_a)
        self.client.post(reverse("client_create"), {
            "name": "Outro", "email": "", "client_approval_required": "on",
            "approval_mode": "any", "approval_minimum": "0",
        })

        self.assertFalse(Membership.objects.filter(user=self.admin).exists())


class CompanyOwnersTests(TestCase):
    def setUp(self):
        self.company_a = make_organization("Empresa A")
        self.company_b = make_organization("Empresa B")
        self.owner = make_owner(self.company_a)
        self.owner.user.set_password("pw-test-123")
        self.owner.user.save()
        Membership.objects.create(user=self.owner.user, organization=self.company_b, role=Role.OWNER.value)
        self.client.force_login(self.owner.user)

    def test_an_owner_cannot_create_a_company(self):
        self.assertEqual(self.client.get(reverse("organization_create")).status_code, 403)
        self.assertEqual(self.client.post(reverse("organization_create"), {
            "name": "Nova", "timezone": "UTC", "owner_name": "X", "owner_email": "x@example.com",
        }).status_code, 403)
        self.assertFalse(Organization.objects.filter(name="Nova").exists())

    def test_an_owner_cannot_open_the_company_list_or_open_a_company_as_administrator(self):
        self.assertEqual(self.client.get(reverse("organization_list")).status_code, 403)
        self.assertEqual(self.client.post(reverse("organization_open", args=[self.company_b.pk])).status_code, 403)

    def test_an_owner_can_work_in_each_of_their_companies(self):
        self.client.post(reverse("organization_switch"), {"membership": str(
            Membership.objects.get(user=self.owner.user, organization=self.company_b).pk
        )})

        self.assertContains(self.client.get(reverse("home")), "Empresa B")


class PlatformOverviewTests(TestCase):
    """AUTH-031: counts and dates for every company, never the company's own names or content."""

    def setUp(self):
        self.admin = User.objects.create_superuser("platform", email="platform@example.com", password="pw-test-123")
        self.company = make_organization("Empresa Overview")
        make_owner(self.company)
        Client.objects.create(organization=self.company, name="Cliente Secreto")
        Client.objects.create(organization=self.company, name="Cliente Arquivado", archived_at=timezone.now())
        self.client.force_login(self.admin)

    def test_the_overview_shows_counts_for_each_company(self):
        response = self.client.get(reverse("organization_list"))

        self.assertContains(response, "1 people · 1 clients · 0 content pieces")

    def test_the_overview_does_not_show_client_names_or_content(self):
        response = self.client.get(reverse("organization_list"))

        self.assertNotContains(response, "Cliente Secreto")
        self.assertNotContains(response, "Cliente Arquivado")

    def test_a_company_with_no_activity_says_so(self):
        response = self.client.get(reverse("organization_list"))

        self.assertContains(response, "No activity yet.")
