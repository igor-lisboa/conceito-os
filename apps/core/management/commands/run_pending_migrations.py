"""Apply the database migrations that have not run yet, with a list first (deploy runbook).

    python manage.py run_pending_migrations --dry-run   list what is pending, change nothing
    python manage.py run_pending_migrations             list, then apply them

The production build runs this command (vercel_build.py). Use it by hand when a migration
must run outside a deploy: it prints the database it works on and the migrations before it applies them,
and it exits non-zero when a migration fails, so the failure is visible.
"""

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor


class Command(BaseCommand):
    help = "List the pending database migrations, then apply them (use --dry-run to only list)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run", action="store_true", help="List the pending migrations and change nothing."
        )

    def handle(self, *args, **options):
        settings_dict = connection.settings_dict
        self.stdout.write(f"Database: {settings_dict.get('NAME')} on {settings_dict.get('HOST') or 'local socket'}")

        executor = MigrationExecutor(connection)
        plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
        if not plan:
            self.stdout.write(self.style.SUCCESS("No pending migrations."))
            return

        self.stdout.write(f"{len(plan)} pending migration(s):")
        for migration, _backwards in plan:
            self.stdout.write(f"  {migration.app_label}.{migration.name}")

        if options["dry_run"]:
            self.stdout.write("Dry run: nothing was applied.")
            return

        try:
            call_command("migrate", interactive=False, verbosity=1)
        except Exception as error:  # noqa: BLE001 - report every failure and stop with a non-zero exit
            raise CommandError(f"Migration failed; the database may be partly migrated: {error}") from error
        self.stdout.write(self.style.SUCCESS("Pending migrations applied."))
