"""Platform administrators create companies and name the first owner (D-47, option A).

The administrator does not become a member of the company, so the company's data stays out of
their reach. Only platform administrators (superusers) can open the screen or call the service.
"""

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.urls import reverse

from apps.accounts import team
from apps.accounts.models import Membership, Organization, Role

User = get_user_model()


class OrganizationCreateTests(TestCase):
    def setUp(self):
        self.platform_admin = User.objects.create_superuser("admin", email="admin@example.com", password="pw-test-123")
        self.person = User.objects.create_user("ana", email="ana@example.com", password="pw-test-123")
        self.url = reverse("organization_create")
        self.form_data = {
            "name": "Agência Nova",
            "timezone": "America/Sao_Paulo",
            "owner_name": "Bruno",
            "owner_email": "Bruno@Example.com",
        }

    # AUTH-010, AUTH-029: a company is created by a platform administrator, with its owner invited by email.
    def test_superuser_creates_company_with_owner_invited_by_email(self):
        self.client.force_login(self.platform_admin)

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(self.url, self.form_data)

        self.assertEqual(response.status_code, 302)
        organization = Organization.objects.get(name="Agência Nova")
        owner = User.objects.get(email="bruno@example.com")
        membership = Membership.objects.get(user=owner, organization=organization)
        self.assertEqual(membership.role, Role.OWNER)
        self.assertFalse(owner.has_usable_password())
        self.assertEqual(owner.first_name, "Bruno")
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("bruno@example.com", mail.outbox[0].to)
        self.assertIn("/accounts/activate/", mail.outbox[0].body)  # the owner sets their own password (D-80)

    def test_platform_admin_is_not_made_a_member(self):
        self.client.force_login(self.platform_admin)

        self.client.post(self.url, self.form_data)

        organization = Organization.objects.get(name="Agência Nova")
        self.assertFalse(Membership.objects.filter(user=self.platform_admin, organization=organization).exists())

    def test_existing_account_joins_the_new_company_as_owner(self):
        self.client.force_login(self.platform_admin)
        form_data = {**self.form_data, "owner_email": self.person.email}

        self.client.post(self.url, form_data)

        organization = Organization.objects.get(name="Agência Nova")
        self.assertEqual(User.objects.filter(email=self.person.email).count(), 1)
        self.assertEqual(
            Membership.objects.get(user=self.person, organization=organization).role,
            Role.OWNER,
        )

    def test_non_superuser_gets_forbidden_and_nothing_is_created(self):
        self.client.force_login(self.person)

        response = self.client.post(self.url, self.form_data)

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Organization.objects.filter(name="Agência Nova").exists())

    def test_anonymous_is_sent_to_login(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response["Location"])

    def test_service_refuses_non_superuser(self):
        with self.assertRaises(PermissionDenied):
            team.create_organization(
                self.person,
                name="X",
                timezone_name="America/Sao_Paulo",
                owner_name="Bruno",
                owner_email="bruno@example.com",
            )
        self.assertFalse(Organization.objects.filter(name="X").exists())

    def test_invalid_form_creates_nothing(self):
        self.client.force_login(self.platform_admin)

        response = self.client.post(self.url, {**self.form_data, "owner_email": "not-an-email"})

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Organization.objects.filter(name="Agência Nova").exists())
