"""The link page and its access log (DLV-041, POR-017, POR-021, POR-022, SEC-019, SEC-021, SEC-022).

The review page itself is DLV-042, so a valid link only shows the "being prepared" page here.
"""

import datetime as dt
from unittest import mock

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import LoginFailure
from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.exceptions import Forbidden
from apps.core.testing import make_membership, make_organization, make_owner
from apps.portal import links
from apps.portal.link_views import PAGE_REVIEW
from apps.portal.models import ApprovalLink, ApprovalLinkAccess

INVALID_TEXT = "This link is no longer valid."
UA = "Mozilla/5.0 (test browser)"


class LinkPageTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client_record = Client.objects.create(organization=self.agency, name="Padaria")
        self.link = links.create_link(self.owner, self.client_record)
        self.token = self.link.token

    def _open(self, token=None, **extra):
        headers = {"HTTP_USER_AGENT": UA, **extra}
        return self.client.get(reverse("approval_link_page", args=[token or self.token]), **headers)

    def test_a_valid_link_opens_the_page_and_the_opening_is_logged(self):
        self.client_record.approval_without_login = True
        self.client_record.save(update_fields=["approval_without_login"])
        response = self._open(HTTP_X_FORWARDED_FOR="203.0.113.7, 10.0.0.1")

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, PAGE_REVIEW)
        access = ApprovalLinkAccess.objects.get()
        self.assertEqual(access.approval_link, self.link)
        self.assertEqual(access.ip_address, "203.0.113.7")  # the first address of X-Forwarded-For (Vercel)
        self.assertEqual(access.user_agent, UA)
        self.assertEqual(access.typed_name, "")  # filled in by DLV-042 and DLV-043

    def test_without_approval_without_login_the_link_asks_for_sign_in_and_shows_no_posts(self):
        # POR-023: with the setting off, the link shows no content; the opening is still recorded (POR-017).
        response = self._open()

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "portal/link_signin.html")
        self.assertNotContains(response, 'class="review-page"')
        self.assertEqual(ApprovalLinkAccess.objects.count(), 1)

    def test_each_opening_is_its_own_row(self):
        self._open()
        self._open()

        self.assertEqual(ApprovalLinkAccess.objects.filter(approval_link=self.link).count(), 2)

    def test_unknown_revoked_and_expired_links_get_the_same_friendly_page(self):
        unknown = self.client.get(reverse("approval_link_page", args=["nao-existe-123"]))
        links.revoke_link(self.owner, self.client_record)
        revoked = self._open()
        new = links.create_link(self.owner, self.client_record)
        ApprovalLink.objects.filter(pk=new.pk).update(created_at=timezone.now() - dt.timedelta(days=31))
        expired = self.client.get(reverse("approval_link_page", args=[new.token]))

        for response in (unknown, revoked, expired):
            self.assertEqual(response.status_code, 404)
            self.assertContains(response, INVALID_TEXT, status_code=404)
            self.assertContains(response, "Please ask your agency for a new one.", status_code=404)
            self.assertNotContains(response, "Padaria", status_code=404)  # no content, not even the client's name
        self.assertEqual(ApprovalLinkAccess.objects.count(), 0)

    def test_a_link_of_an_archived_client_gets_the_invalid_page(self):
        self.client_record.archived_at = timezone.now()
        self.client_record.save(update_fields=["archived_at"])

        response = self._open()

        self.assertContains(response, INVALID_TEXT, status_code=404)
        self.assertEqual(ApprovalLinkAccess.objects.count(), 0)

    def test_every_link_page_is_sent_same_origin_not_indexed_and_not_cached(self):
        valid = self._open()
        invalid = self.client.get(reverse("approval_link_page", args=["nao-existe-123"]))

        for response in (valid, invalid):
            self.assertEqual(response["Referrer-Policy"], "same-origin")  # SEC-022, D-154
            self.assertEqual(response["X-Robots-Tag"], "noindex")
            self.assertIn("no-store", response["Cache-Control"])

    def test_a_network_address_over_its_limit_is_refused_for_any_token(self):
        with mock.patch("apps.portal.link_views.LIMIT_PER_ADDRESS", 3):
            for _ in range(3):
                self.assertEqual(self._open().status_code, 200)
            limited = self._open()
            unknown = self.client.get(reverse("approval_link_page", args=["nao-existe-123"]))

        self.assertEqual(limited.status_code, 429)
        self.assertContains(limited, "Too many visits.", status_code=429)
        self.assertEqual(unknown.status_code, 429)
        self.assertEqual(ApprovalLinkAccess.objects.count(), 3)  # the refused visit is not logged

    def test_a_link_over_its_limit_is_refused_from_any_address(self):
        with mock.patch("apps.portal.link_views.LIMIT_PER_LINK", 2):
            self._open(REMOTE_ADDR="198.51.100.1")
            self._open(REMOTE_ADDR="198.51.100.2")
            third = self._open(REMOTE_ADDR="198.51.100.3")

        self.assertEqual(third.status_code, 429)

    def test_the_token_is_never_written_to_the_log_or_the_counters(self):
        self._open()

        keys = " ".join(LoginFailure.objects.values_list("key", flat=True))
        self.assertNotIn(self.token, keys)
        self.assertNotIn(self.token, str(list(ApprovalLinkAccess.objects.values())))

    def test_an_opening_cannot_be_changed_once_written(self):
        self._open()
        access = ApprovalLinkAccess.objects.get()

        with self.assertRaisesMessage(RuntimeError, "append-only"):
            access.ip_address = "192.0.2.1"
            access.save()


class LinkAccessLogTeamTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.manager = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="gestora")
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")
        self.client_record = Client.objects.create(organization=self.agency, name="Padaria")
        ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=self.manager)
        ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=self.creative)
        self.link = links.create_link(self.owner, self.client_record)
        self.client.get(reverse("approval_link_page", args=[self.link.token]), HTTP_USER_AGENT=UA,
                        HTTP_X_FORWARDED_FOR="203.0.113.9")

    def test_the_owner_sees_the_access_log_on_the_client_page(self):
        self.client.force_login(self.owner.user)

        page = self.client.get(reverse("client_detail", args=[self.client_record.pk]))

        self.assertContains(page, "Access log")
        self.assertContains(page, "203.0.113.9")
        self.assertContains(page, UA)
        self.assertContains(page, "N/D")  # no typed name yet

    def test_an_account_manager_sees_the_access_log_too(self):
        self.client.force_login(self.manager.user)

        page = self.client.get(reverse("client_detail", args=[self.client_record.pk]))

        self.assertContains(page, "203.0.113.9")

    def test_the_access_log_is_for_managers_only(self):
        with self.assertRaises(Forbidden):
            links.recent_accesses(self.creative, self.client_record)
