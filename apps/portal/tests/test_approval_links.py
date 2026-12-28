"""Client approval links, team side (DLV-040, POR-019, POR-020, POR-022, SEC-018, SEC-019, DAT-016, EVT-007).

The visit side (access log, friendly invalid page, review page) is DLV-041 to DLV-042; here `find_valid_link`
is tested as the only lookup a link page may use.
"""

import datetime as dt
import hashlib

from django.conf import settings
from django.core.exceptions import DisallowedHost
from django.db import connection
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.exceptions import DomainError
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner
from apps.portal import links
from apps.portal.models import ApprovalLink


class ApprovalLinkRulesTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client_record = Client.objects.create(organization=self.agency, name="Padaria")

    def _create(self):
        return links.create_link(self.owner, self.client_record)

    def test_a_new_link_is_active_and_its_address_carries_the_token(self):
        link = self._create()

        self.assertEqual(links.status_of(link, self.client_record), links.STATUS_ACTIVE)
        self.assertTrue(links.link_url(link).startswith(f"{settings.SITE_URL}/review/"))
        self.assertIsNotNone(links.find_valid_link(link.token))

    def test_the_token_is_stored_only_as_a_hash_and_encrypted(self):
        link = self._create()
        plain = link.token

        with connection.cursor() as cursor:
            cursor.execute("SELECT token_hash, token FROM approval_links WHERE id = %s", [link.pk.hex])
            stored_hash, stored_token = cursor.fetchone()

        self.assertEqual(stored_hash, hashlib.sha256(plain.encode("utf-8")).hexdigest())
        self.assertNotIn(plain, stored_hash)
        self.assertNotEqual(stored_token, plain)
        self.assertNotIn(plain, stored_token)
        self.assertTrue(stored_token.startswith("gAAAAA"))  # Fernet, as the MFA secret (TD-S11)
        self.assertEqual(ApprovalLink.objects.get(pk=link.pk).token, plain)  # Copy still works

    def test_the_token_has_at_least_128_bits(self):
        link = self._create()

        self.assertGreaterEqual(len(link.token) * 6, 128)

    def test_one_active_link_per_client(self):
        self._create()

        with self.assertRaisesMessage(DomainError, "already has an active link"):
            self._create()
        self.assertEqual(ApprovalLink.objects.filter(client=self.client_record, revoked_at__isnull=True).count(), 1)

    def test_regenerate_revokes_the_old_link_at_once(self):
        old = self._create()

        new = links.regenerate_link(self.owner, self.client_record)

        self.assertEqual(ApprovalLink.objects.filter(client=self.client_record, revoked_at__isnull=True).count(), 1)
        self.assertIsNone(links.find_valid_link(old.token))
        self.assertIsNotNone(links.find_valid_link(new.token))

    def test_revoke_refuses_the_link_and_a_second_revoke_has_nothing_to_do(self):
        link = self._create()

        links.revoke_link(self.owner, self.client_record)

        self.assertIsNone(links.find_valid_link(link.token))
        with self.assertRaisesMessage(DomainError, "no link to revoke"):
            links.revoke_link(self.owner, self.client_record)

    def test_an_expired_link_is_refused(self):
        link = self._create()
        ApprovalLink.objects.filter(pk=link.pk).update(created_at=timezone.now() - dt.timedelta(days=31))
        link.refresh_from_db()

        self.assertEqual(links.status_of(link, self.client_record), links.STATUS_EXPIRED)
        self.assertIsNone(links.find_valid_link(link.token))

    def test_a_change_of_the_days_applies_to_the_active_link(self):
        link = self._create()
        ApprovalLink.objects.filter(pk=link.pk).update(created_at=timezone.now() - dt.timedelta(days=31))
        link.refresh_from_db()
        self.client_record.link_valid_days = 60
        self.client_record.save(update_fields=["link_valid_days"])

        self.assertIsNotNone(links.find_valid_link(link.token))

    def test_a_link_that_does_not_expire_stays_valid(self):
        link = self._create()
        ApprovalLink.objects.filter(pk=link.pk).update(created_at=timezone.now() - dt.timedelta(days=900))
        link.refresh_from_db()
        self.client_record.link_expires = False
        self.client_record.save(update_fields=["link_expires"])

        self.assertIsNone(links.expires_at(link, self.client_record))
        self.assertIsNotNone(links.find_valid_link(link.token))

    def test_creating_after_an_expired_link_replaces_it(self):
        old = self._create()
        ApprovalLink.objects.filter(pk=old.pk).update(created_at=timezone.now() - dt.timedelta(days=31))

        new = self._create()

        old.refresh_from_db()
        self.assertIsNotNone(old.revoked_at)
        self.assertIsNotNone(links.find_valid_link(new.token))

    def test_an_archived_client_has_no_working_link(self):
        link = self._create()
        self.client_record.archived_at = timezone.now()
        self.client_record.save(update_fields=["archived_at"])

        self.assertIsNone(links.find_valid_link(link.token))

    def test_unknown_or_empty_tokens_find_nothing(self):
        self._create()

        self.assertIsNone(links.find_valid_link("nao-existe"))
        self.assertIsNone(links.find_valid_link(""))
        self.assertIsNone(links.find_valid_link(None))

    def test_history_lists_every_link_with_its_status(self):
        first = self._create()
        links.regenerate_link(self.owner, self.client_record)

        history = links.history(self.owner, self.client_record)

        self.assertEqual(len(history), 2)
        statuses = {link.pk: status for link, status in history}
        self.assertEqual(statuses[first.pk], links.STATUS_REVOKED)

    def test_every_action_is_audited_without_the_token(self):
        link = self._create()
        links.regenerate_link(self.owner, self.client_record)

        events = AuditEvent.objects.filter(action__startswith="approval_link.")
        self.assertEqual(sorted(e.action for e in events), [
            "approval_link.created", "approval_link.created", "approval_link.revoked",
        ])
        for event in events:
            self.assertNotIn(link.token, str(event.metadata))


class ApprovalLinkTeamAccessTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="gestora")
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")
        self.client_record = Client.objects.create(organization=self.agency, name="Padaria")
        self.other_record = Client.objects.create(organization=self.agency, name="Outra")
        ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=self.manager)
        ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=self.creative)
        self.url = reverse("client_approval_link", args=[self.client_record.pk])

    def test_the_owner_creates_a_link_from_the_client_page_and_sees_its_address(self):
        self.client.force_login(self.owner.user)

        response = self.client.post(self.url, {"action": "create"}, follow=True)

        self.assertEqual(ApprovalLink.objects.filter(client=self.client_record).count(), 1)
        link = ApprovalLink.objects.get(client=self.client_record)
        self.assertContains(response, "Approval link created.")
        self.assertContains(response, links.link_url(link, response.wsgi_request))
        self.assertContains(response, 'class="approval-link-panel"')

    def test_an_assigned_account_manager_can_manage_the_link(self):
        self.client.force_login(self.manager.user)

        self.client.post(self.url, {"action": "create"})
        self.client.post(self.url, {"action": "regenerate"})
        response = self.client.post(self.url, {"action": "revoke"})

        self.assertEqual(response.status_code, 302)
        self.assertEqual(ApprovalLink.objects.filter(client=self.client_record, revoked_at__isnull=True).count(), 0)

    def test_a_creative_is_forbidden_and_does_not_see_the_panel(self):
        self.client.force_login(self.creative.user)

        response = self.client.post(self.url, {"action": "create"})
        page = self.client.get(reverse("client_detail", args=[self.client_record.pk]))

        self.assertEqual(response.status_code, 403)
        self.assertFalse(ApprovalLink.objects.exists())
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, 'class="approval-link-panel"')

    def test_an_account_manager_without_the_client_gets_not_found(self):
        self.client.force_login(self.manager.user)

        response = self.client.post(reverse("client_approval_link", args=[self.other_record.pk]), {"action": "create"})

        self.assertEqual(response.status_code, 404)
        self.assertFalse(ApprovalLink.objects.filter(client=self.other_record).exists())

    def test_an_unknown_action_changes_nothing(self):
        self.client.force_login(self.owner.user)

        self.client.post(self.url, {"action": "apagar-tudo"})

        self.assertFalse(ApprovalLink.objects.exists())

    def test_a_second_create_shows_a_message_and_keeps_one_link(self):
        self.client.force_login(self.owner.user)
        self.client.post(self.url, {"action": "create"})

        response = self.client.post(self.url, {"action": "create"}, follow=True)

        self.assertContains(response, "already has an active link")
        self.assertEqual(ApprovalLink.objects.filter(client=self.client_record, revoked_at__isnull=True).count(), 1)

    def test_the_page_shows_the_history_of_past_links(self):
        self.client.force_login(self.owner.user)
        self.client.post(self.url, {"action": "create"})
        self.client.post(self.url, {"action": "regenerate"})

        page = self.client.get(reverse("client_detail", args=[self.client_record.pk]))

        self.assertEqual(len(page.context["approval_history_page"]), 2)
        self.assertContains(page, "Past links")


@override_settings(SITE_URL="https://fallback.example")
class ApprovalLinkHostTests(TestCase):
    """D-155 (answer 2A): the address comes from the request's host; SITE_URL is the fallback (Claude's call)."""

    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client_record = Client.objects.create(organization=self.agency, name="Padaria")
        self.link = links.create_link(self.owner, self.client_record)

    def test_without_a_request_the_site_url_setting_is_the_fallback(self):
        self.assertEqual(links.link_url(self.link), f"https://fallback.example/review/{self.link.token}/")

    def test_with_a_request_the_request_host_is_used(self):
        request = RequestFactory().get("/", HTTP_HOST="localhost")

        self.assertEqual(links.link_url(self.link, request), f"http://localhost/review/{self.link.token}/")

    def test_behind_a_proxy_the_scheme_comes_from_the_trusted_ssl_header(self):
        request = RequestFactory().get("/", HTTP_HOST="localhost", HTTP_X_FORWARDED_PROTO="https")

        self.assertEqual(links.link_url(self.link, request), f"https://localhost/review/{self.link.token}/")

    def test_a_forwarded_host_is_not_trusted(self):
        request = RequestFactory().get("/", HTTP_HOST="localhost", HTTP_X_FORWARDED_HOST="evil.example")

        self.assertEqual(links.link_url(self.link, request), f"http://localhost/review/{self.link.token}/")

    def test_a_host_outside_allowed_hosts_is_refused(self):
        request = RequestFactory().get("/", HTTP_HOST="evil.example")

        with self.assertRaises(DisallowedHost):
            links.link_url(self.link, request)

    def test_the_team_copy_address_follows_the_request_host(self):
        self.client.force_login(self.owner.user)

        response = self.client.get(reverse("client_detail", args=[self.client_record.pk]))

        self.assertContains(response, f"http://testserver/review/{self.link.token}/")
        self.assertNotContains(response, f"https://fallback.example/review/{self.link.token}/")
