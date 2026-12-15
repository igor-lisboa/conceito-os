"""Create the first administrator, or update an existing one. Safe to run again.

No password is set by this command (D-80, G-26): the new administrator gets an activation
email with a link, valid for 7 days, and sets their own password there. In development
the link is also printed.

    python manage.py create_initial_admin

What it does:
- creates the user if the email is new, as a superuser that can open /admin/, with no password;
- sends the activation email to a new administrator;
- if the user exists, makes sure the superuser flags are on and changes nothing else;
- creates the organization (default "Conceito Co") and makes the user its owner.
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts import activation
from apps.accounts.models import Membership, Organization
from apps.accounts.roles import Role

User = get_user_model()


class Command(BaseCommand):
    help = "Create or update the first administrator (reads INITIAL_ADMIN_* variables). Sends an activation email."

    def add_arguments(self, parser):
        import os

        parser.add_argument("--email", default=os.environ.get("INITIAL_ADMIN_EMAIL"))
        parser.add_argument("--name", default=os.environ.get("INITIAL_ADMIN_NAME", "Administrador"))
        parser.add_argument(
            "--organization",
            default=os.environ.get("INITIAL_ADMIN_ORGANIZATION", "Conceito Co"),
        )

    def handle(self, *args, **options):
        email = (options["email"] or "").strip().lower()
        if not email:
            raise CommandError("Set INITIAL_ADMIN_EMAIL (in .env) or pass --email.")

        created = False
        with transaction.atomic():
            user = User.objects.filter(email__iexact=email).first()
            if user is None:
                user = User.objects.create_superuser(
                    username=email,
                    email=email,
                    password=None,  # no password: the administrator sets their own (D-80)
                    first_name=options["name"],
                )
                created = True
                self.stdout.write(self.style.SUCCESS(f"Created administrator {email}. Activation email sent."))
            else:
                user.is_active = True
                user.is_staff = True
                user.is_superuser = True
                user.save()
                self.stdout.write(f"Administrator {email} already exists; flags updated.")

            organization, _ = Organization.objects.get_or_create(name=options["organization"])
            Membership.objects.get_or_create(
                user=user,
                organization=organization,
                defaults={"role": Role.OWNER.value},
            )
            if created:
                transaction.on_commit(lambda: activation.send_activation_email(user, organization.name))
        self.stdout.write(f"Owner of organization '{organization.name}'.")
