"""Copy clients, with everything they have, from one instance to another (DTR-012).

    python manage.py copy_clients --from https://a.example --to https://b.example --list
    python manage.py copy_clients --from https://a.example --to https://b.example --client <id> [--client <id>]
    python manage.py copy_clients --from https://a.example --to https://b.example --all

Both instances need DATA_TRANSFER_ENABLED (see docs/deployment.md). The tokens are read from DATA_TRANSFER_FROM_TOKEN
and DATA_TRANSFER_TO_TOKEN, never from the command line, where they would stay in the shell history. This command does
not touch the database of the machine it runs on. It can be run again after a fault.
"""

import os

from django.core.management.base import BaseCommand, CommandError

from apps.transfer.errors import TransferRefused
from apps.transfer.remote import Remote


class Command(BaseCommand):
    help = "Copy clients, with everything they have, from one instance to another."

    def add_arguments(self, parser):
        parser.add_argument("--from", dest="source", required=True, help="Address of the instance to copy from.")
        parser.add_argument("--to", dest="target", required=True, help="Address of the instance to copy to.")
        what = parser.add_mutually_exclusive_group(required=True)
        what.add_argument("--list", action="store_true", help="Only list the clients of the first instance.")
        what.add_argument("--client", action="append", help="Id of a client to copy. Can be repeated.")
        what.add_argument("--all", action="store_true", help="Copy every client, archived ones included.")
        parser.add_argument(
            "--replace", action="store_true",
            help="Records already on the second instance get the values of the first. Changes made there are lost.",
        )

    def handle(self, *args, **options):
        try:
            source = Remote(options["source"], self._token("DATA_TRANSFER_FROM_TOKEN"))
            clients = source.get("clients/")["clients"]
            if options["list"]:
                for client in clients:
                    self.stdout.write(f"{client['id']}  {client['name']}{' (archived)' if client['archived'] else ''}")
                return
            target = Remote(options["target"], self._token("DATA_TRANSFER_TO_TOKEN"))
            if source.base == target.base:
                raise CommandError("The two addresses are the same.")
            wanted = [client["id"] for client in clients] if options["all"] else options["client"]
            complete = [self._copy(source, target, client, options["replace"]) for client in wanted]
        except TransferRefused as refusal:
            raise CommandError(str(refusal)) from refusal
        if not all(complete):
            raise CommandError("Some records are missing on the second instance. Run the command again.")

    def _token(self, name):
        token = os.environ.get(name, "")
        if not token:
            raise CommandError(f"Set {name} in the environment.")
        return token

    def _copy(self, source, target, client, replace):
        done, people, cursor = {"created": 0, "replaced": 0, "kept": 0}, set(), ""
        while cursor is not None:
            page = source.get(f"clients/{client}/export/", cursor=cursor)
            result = target.post("import/", page, existing="replace" if replace else "keep")
            for name in done:
                done[name] += result[name]
            people.update(result["without_access"])
            for item in page["left_behind"]:
                self.stdout.write(self.style.WARNING(
                    f"  {item['table']} {item['id']}: {item['field']} was left empty, it belongs to another client."
                ))
            cursor = page["next"]
        return self._report(source, target, client, done, people)

    def _report(self, source, target, client, done, people):
        """Compare the two instances table by table: a copy is complete only when nothing is missing (DTR-008)."""
        there, here = source.get(f"clients/{client}/"), target.get(f"clients/{client}/")
        self.stdout.write(
            f"{there['name']}: {done['created']} created, {done['replaced']} replaced, {done['kept']} already there."
        )
        if people:
            self.stdout.write(
                f"  Arrived without access, for an owner to restore on the team page: {', '.join(sorted(people))}"
            )
        missing = {
            table: count - here["rows"][table] for table, count in there["rows"].items() if here["rows"][table] < count
        }
        for table, count in missing.items():
            self.stdout.write(self.style.ERROR(f"  {table}: {count} missing."))
        return not missing
