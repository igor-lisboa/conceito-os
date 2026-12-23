"""Create demo accounts inside our own system, one per role, with one demo client (for trying the app).

Everything is fake and labelled "DEMO": the company, the client and the emails (example.test is a reserved
domain, so no mail can reach a real person). Nothing is created in any outside service.

    python manage.py seed_demo_accounts             # shows what would be created, writes nothing
    python manage.py seed_demo_accounts --confirm   # writes it (safe to run again)

The demo password is for demo accounts only. Do not run this against a company with real data.
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from apps.accounts.models import Membership, Organization
from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess

DEMO_NAME = "DEMO · Agência Exemplo"
DEMO_PASSWORD = "demo-senha-123"  # demo accounts only
PEOPLE = [
    ("demo.owner", Role.OWNER, "Dona Demo (owner)"),
    ("demo.manager", Role.ACCOUNT_MANAGER, "Ana Demo (account manager)"),
    ("demo.creative", Role.CREATIVE, "Bia Demo (creative)"),
    ("demo.freelancer", Role.FREELANCER, "Feli Demo (freelancer)"),
    ("demo.client", Role.CLIENT, "Padeiro Demo (end client)"),
]
DEMO_CLIENT = "DEMO · Padaria Exemplo"


class Command(BaseCommand):
    help = "Create labelled demo accounts (one per role) and a demo client. Writes only with --confirm."

    def add_arguments(self, parser):
        parser.add_argument(
            "--confirm", action="store_true", help="Write the demo data (without it, nothing is written)."
        )

    def handle(self, *args, **options):
        plan = [f"{username}@example.test as {role.label}" for username, role, _ in PEOPLE]
        if not options["confirm"]:
            self.stdout.write("Would create (nothing written; add --confirm):")
            self.stdout.write(f"  company: {DEMO_NAME}")
            self.stdout.write(f"  client: {DEMO_CLIENT}")
            for line in plan:
                self.stdout.write(f"  {line}")
            return
        seed_demo()
        self.stdout.write(self.style.SUCCESS(f"Demo data ready: {DEMO_NAME}. Password: {DEMO_PASSWORD}"))


def seed_demo():
    User = get_user_model()
    organization, _ = Organization.objects.get_or_create(name=DEMO_NAME)
    client, _ = Client.objects.get_or_create(organization=organization, name=DEMO_CLIENT)
    members = {}
    for username, role, full_name in PEOPLE:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={"email": f"{username}@example.test", "first_name": full_name},
        )
        if created:
            user.set_password(DEMO_PASSWORD)
            user.save()
        membership, _ = Membership.objects.get_or_create(user=user, organization=organization, role=role)
        members[role] = membership
    for role in (Role.ACCOUNT_MANAGER, Role.CREATIVE, Role.FREELANCER, Role.CLIENT):
        ClientAccess.objects.get_or_create(organization=organization, client=client, membership=members[role])
    return organization
