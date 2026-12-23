"""The demo seed (fake data inside our system only): dry run writes nothing; --confirm creates one account per role."""

from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from apps.accounts.models import Membership, Organization
from apps.clients.models import ClientAccess


class SeedDemoAccountsTests(TestCase):
    def test_dry_run_writes_nothing(self):
        out = StringIO()
        call_command("seed_demo_accounts", stdout=out)
        self.assertIn("nothing written", out.getvalue())
        self.assertFalse(Organization.objects.filter(name__startswith="DEMO").exists())

    def test_confirm_creates_one_account_per_role_and_is_safe_to_repeat(self):
        call_command("seed_demo_accounts", "--confirm", stdout=StringIO())
        call_command("seed_demo_accounts", "--confirm", stdout=StringIO())
        organization = Organization.objects.get(name__startswith="DEMO")
        roles = sorted(Membership.objects.filter(organization=organization).values_list("role", flat=True))
        self.assertEqual(roles, sorted(["owner", "account_manager", "creative", "freelancer", "client"]))
        self.assertEqual(get_user_model().objects.filter(email__endswith="@example.test").count(), 5)
        self.assertEqual(ClientAccess.objects.filter(organization=organization).count(), 4)

    def test_demo_accounts_can_log_in(self):
        call_command("seed_demo_accounts", "--confirm", stdout=StringIO())
        self.assertTrue(self.client.login(username="demo.owner@example.test", password="demo-senha-123"))
