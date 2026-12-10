"""Send the task due-date reminders (NTF-007). Run it once a day; it is safe to run again.

    python manage.py send_due_reminders
"""

from django.core.management.base import BaseCommand

from apps.tasks.notify import send_due_reminders


class Command(BaseCommand):
    help = "Remind responsible people about open tasks that are coming due (once per task and due date)."

    def handle(self, *args, **options):
        written = send_due_reminders()
        self.stdout.write(f"{written} reminder(s) written.")
