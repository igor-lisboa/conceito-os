"""The manual migration command lists what is pending and applies it only when asked (deploy runbook)."""

from io import StringIO

from django.core.management import call_command
from django.test import TestCase


class RunPendingMigrationsTests(TestCase):
    def test_reports_the_database_and_that_nothing_is_pending(self):
        out = StringIO()

        call_command("run_pending_migrations", stdout=out)

        self.assertIn("Database:", out.getvalue())
        self.assertIn("No pending migrations.", out.getvalue())

    def test_dry_run_changes_nothing_and_says_so(self):
        out = StringIO()

        call_command("run_pending_migrations", "--dry-run", stdout=out)

        self.assertIn("No pending migrations.", out.getvalue())
        self.assertNotIn("Pending migrations applied.", out.getvalue())
