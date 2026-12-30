"""The transfer API is closed by default and opens one organization only (DTR-009 to DTR-012)."""

import json
import os
from io import StringIO
from unittest.mock import patch
from uuid import uuid4

from django.core.management import CommandError, call_command
from django.test import Client as Browser
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.clients.models import Client
from apps.core.models import AuditEvent
from apps.core.testing import make_organization
from apps.transfer import exporting
from apps.transfer.errors import TransferRefused
from apps.transfer.exporting import summary
from apps.transfer.registry import EXPORTED
from apps.transfer.remote import Remote

from .sample import Sample, make_target, wipe

TOKEN = "t" * 32


def opened(organization, token=TOKEN, enabled=True):
    return override_settings(
        DATA_TRANSFER_ENABLED=enabled, DATA_TRANSFER_TOKEN=token, DATA_TRANSFER_ORGANIZATION=str(organization.pk))


class ApiAccessTests(TestCase):
    def setUp(self):
        self.sample = Sample()
        self.http = Browser(enforce_csrf_checks=True)
        self.urls = [
            ("get", reverse("transfer_clients")),
            ("get", reverse("transfer_summary", args=[self.sample.client.pk])),
            ("get", reverse("transfer_export", args=[self.sample.client.pk])),
            ("post", reverse("transfer_import")),
        ]

    def statuses(self, token=TOKEN):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        return [
            getattr(self.http, method)(url, headers=headers, **({"data": "{}", "content_type": "application/json"}
                                                               if method == "post" else {})).status_code
            for method, url in self.urls
        ]

    # SEC-025, ARC-021
    def test_off_by_default_even_with_a_token_and_even_for_an_owner(self):
        self.http.force_login(self.sample.owner.user)
        self.assertEqual(self.statuses(), [404] * 4)

    def test_off_when_the_flag_is_off_or_the_setup_is_incomplete(self):
        for setup in (opened(self.sample.agency, enabled=False), opened(self.sample.agency, token="short"),
                      opened(self.sample.agency, token=""),
                      override_settings(DATA_TRANSFER_ENABLED=True, DATA_TRANSFER_TOKEN=TOKEN,
                                        DATA_TRANSFER_ORGANIZATION=""),
                      override_settings(DATA_TRANSFER_ENABLED=True, DATA_TRANSFER_TOKEN=TOKEN,
                                        DATA_TRANSFER_ORGANIZATION=str(uuid4()))):
            with setup:
                self.assertEqual(self.statuses(), [404] * 4)

    def test_the_token_is_required_and_a_sign_in_is_not_enough(self):
        self.http.force_login(self.sample.owner.user)
        with opened(self.sample.agency), self.assertLogs("apps.transfer.views", "WARNING"):
            self.assertEqual(self.statuses(token=""), [401] * 4)
            self.assertEqual(self.statuses(token="x" * 32), [401] * 4)
            self.assertEqual(self.statuses(token="ção" * 12), [401] * 4)

    # DTR-013
    def test_the_right_token_opens_it(self):
        with opened(self.sample.agency):
            self.assertEqual(self.statuses(), [200, 200, 200, 409])
            answer = self.http.get(self.urls[2][1], headers={"Authorization": f"Bearer {TOKEN}"})
        self.assertEqual(answer["Cache-Control"], "no-store")
        # SEC-007: each export is in the audit log.
        self.assertEqual(AuditEvent.objects.filter(action=EXPORTED, entity_id=self.sample.client.pk).count(), 2)

    # DTR-010
    def test_another_organizations_client_is_not_found(self):
        """SEC-017."""
        with opened(make_organization("Outra")):
            self.assertEqual(self.statuses(), [200, 404, 404, 409])
            answer = self.http.get(self.urls[0][1], headers={"Authorization": f"Bearer {TOKEN}"})
        self.assertEqual(answer.json(), {"clients": []})

    def test_a_broken_cursor_and_a_broken_page_are_answered_not_crashed(self):
        headers = {"Authorization": f"Bearer {TOKEN}"}
        with opened(self.sample.agency):
            for cursor in ("x", "tasks.Task:x"):
                self.assertEqual(self.http.get(self.urls[2][1], {"cursor": cursor}, headers=headers).status_code, 409)
            page = self.http.post(self.urls[3][1], data="{", content_type="application/json", headers=headers)
            self.assertEqual(page.status_code, 400)


class CopyCommandTests(TestCase):
    """The command, with both instances answered by this one: the first until the wipe, the second after it."""

    def setUp(self):
        self.sample = Sample()
        self.calls = []

    def send(self, remote, url, body):
        self.calls.append(url)
        where = url.split("example", 1)[1]
        headers = {"Authorization": f"Bearer {remote.token}"}
        browser = Browser()
        answer = browser.get(where, headers=headers) if body is None else browser.post(
            where, data=body, content_type="application/json", headers=headers)
        return answer.status_code, json.loads(answer.content) if answer.status_code != 404 else {}

    def run_command(self, *args, send=None):
        out = StringIO()
        tokens = {"DATA_TRANSFER_FROM_TOKEN": TOKEN, "DATA_TRANSFER_TO_TOKEN": TOKEN}
        with patch.dict(os.environ, tokens), patch.object(Remote, "send", send or self.sender()), \
                patch("apps.transfer.remote.time.sleep"):
            call_command("copy_clients", "--from", "https://a.example", "--to", "https://b.example", *args, stdout=out)
        return out.getvalue()

    def sender(self):
        case = self
        return lambda remote, url, body: case.send(remote, url, body)

    def test_it_lists_the_clients(self):
        with opened(self.sample.agency):
            text = self.run_command("--list")
        self.assertIn(f"{self.sample.client.pk}  Padaria", text)

    def test_it_copies_page_by_page_and_compares_the_two_sides(self):
        """DTR-012: the pages of the first instance are recorded, then sent to an empty second one."""
        sample, recorded = self.sample, {}
        client_id = sample.client.pk
        with opened(sample.agency), patch.multiple(exporting, PAGE_ROWS=7):
            cursor = ""
            while cursor is not None:
                recorded[cursor] = json.loads(json.dumps(exporting.export_page(sample.client, cursor)))
                cursor = recorded[cursor]["next"]
        counted = summary(sample.client)
        wipe()
        agency, _owner, _creative = make_target()

        def send(remote, url, body):
            if url.startswith("https://b.example"):
                return self.send(remote, url, body)
            if "/export/" in url:
                from urllib.parse import parse_qs, urlsplit
                return 200, recorded[parse_qs(urlsplit(url).query).get("cursor", [""])[0]]
            if url.endswith("/clients/"):
                return 200, {"clients": [{"id": str(client_id), "name": "Padaria", "archived": False}]}
            return 200, counted

        with opened(agency):
            text = self.run_command("--all", send=send)
        self.assertGreater(len(recorded), 3)
        self.assertIn(f"Padaria: {sum(counted['rows'].values())} created, 0 replaced, 0 already there.", text)
        self.assertIn("Arrived without access", text)
        self.assertEqual(summary(Client.objects.get(pk=client_id))["rows"], counted["rows"])

        counted["rows"]["tasks.Task"] += 1
        with opened(agency), self.assertRaisesMessage(CommandError, "Some records are missing"):
            self.run_command("--all", send=send)

    def test_a_server_fault_is_tried_again_and_a_refusal_is_not(self):
        faults = []

        def broken(status):
            def send(remote, url, body):
                faults.append(url)
                return status, {"error": "no"}
            return send

        for status, tries in ((503, 3), (401, 1)):
            faults.clear()
            with self.assertRaises(CommandError):
                self.run_command("--list", send=broken(status))
            self.assertEqual(len(faults), tries)

    def test_a_plain_http_address_is_refused(self):
        """DTR-011: the token would travel in the open."""
        with self.assertRaisesMessage(TransferRefused, "use https"):
            Remote("http://midiaos.example", TOKEN)
        Remote("http://127.0.0.1:8000", TOKEN)
