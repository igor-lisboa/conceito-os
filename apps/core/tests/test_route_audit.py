"""Route-level permission audit (DLV-083; PRM, SEC-017).

Every route in the project is tried with placeholder ids. A person who is not signed in, or who is a client
person, must never get a page (200) on an internal route. A wrong or random id must not reveal anything
either. The public pages and the client portal are listed below and are tested by their own suites.
"""

import re
from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.test import SimpleTestCase, TestCase
from django.urls import get_resolver, reverse

from apps.accounts.roles import Role
from apps.core.testing import make_membership, make_organization

# Public: reachable without a sign-in, or by a link that is itself the secret (SEC-020).
PUBLIC_NAMES = {
    "landing", "contact", "login", "logout", "website_language", "set_language",
    "account_activate", "password_reset", "password_reset_done", "password_reset_confirm",
    "password_reset_complete",
    "email_image",  # a mail program has no session (NTF-021)
}
# Each signed-in person may use these for their own account, notifications and two-step sign-in (PRM, AUTH).
PERSONAL_NAMES = {
    "account", "account_data_export", "mfa_setup", "mfa_verify", "mfa_disable",
    "notification_list", "notification_open", "notification_read_all", "notification_settings",
}
# Client persons use these; they are checked by the portal suites, not here.
CLIENT_OWN_NAMES_PREFIXES = ("portal",)
# 405 is a refusal too: the route accepts only POST and this was a GET.
REFUSED_STATUSES = (302, 403, 404, 405)
PUBLIC_PATH_PREFIXES = ("admin/", "review/", "i18n/")

CONVERTERS = {"uuid": lambda: str(uuid4()), "int": lambda: "1"}


def _routes():
    def walk(patterns, prefix=""):
        for entry in patterns:
            if hasattr(entry, "url_patterns"):
                yield from walk(entry.url_patterns, prefix + str(entry.pattern))
            else:
                yield prefix + str(entry.pattern), entry.name

    for pattern, name in walk(get_resolver().url_patterns):
        if "(?P" in pattern or "^" in pattern or "$" in pattern:
            continue  # regex routes (admin catch-alls)
        yield pattern, name


def _fill(pattern):
    return re.sub(
        r"<(?:(\w+):)?\w+>",
        lambda m: CONVERTERS.get(m.group(1), lambda: "x")(),
        pattern,
    )


ROUTES = [
    (pattern, name) for pattern, name in _routes()
    if name and name not in PUBLIC_NAMES
    and not pattern.startswith(PUBLIC_PATH_PREFIXES)
]


# NAV-007 (server block only): anonymous people and client persons get no page on internal routes.
# Hiding the modules in the menu, and the block for creatives and managers, are covered by the module tests.
class RouteAuditTests(TestCase):
    def setUp(self):
        self.agency = make_organization("Agência Rota")
        self.client_person = make_membership(self.agency, Role.CLIENT, username="pessoa-cliente")

    def assertRefused(self, response, path):
        self.assertIn(
            response.status_code, REFUSED_STATUSES,
            f"{path} answered {response.status_code} to someone who must not see it",
        )

    def test_anonymous_people_are_refused_on_every_internal_route(self):
        for pattern, name in ROUTES:
            if name.startswith(CLIENT_OWN_NAMES_PREFIXES):
                continue
            path = "/" + _fill(pattern)
            with self.subTest(route=name):
                self.assertRefused(self.client.get(path), path)

    def test_client_persons_are_refused_on_every_internal_route(self):
        self.client.force_login(self.client_person.user)
        for pattern, name in ROUTES:
            if name.startswith(CLIENT_OWN_NAMES_PREFIXES) or name in PERSONAL_NAMES:
                continue
            path = "/" + _fill(pattern)
            with self.subTest(route=name):
                self.assertRefused(self.client.get(path), path)

    def test_personal_pages_need_a_sign_in(self):
        for pattern, name in ROUTES:
            if name in PERSONAL_NAMES:
                path = "/" + _fill(pattern)
                with self.subTest(route=name):
                    self.assertRefused(self.client.get(path), path)

    def test_the_audit_covers_routes(self):
        # Guards the walker itself: a silent empty list would pass the tests above.
        self.assertGreater(len(ROUTES), 100)
        self.assertTrue(reverse("finance_entries").startswith("/finance/"))


# Reached without a link in our own pages: an address kept for old bookmarks, Django's steps after the reset email,
# and chat addresses built from a prefix.
ROUTES_WITHOUT_A_LINK = {
    "client_briefing", "password_reset_done", "password_reset_confirm", "password_reset_complete",
    "client_chat_edit", "client_chat_delete", "portal_general_edit", "portal_general_delete",
    # For machines, never a page (DTR-009).
    "transfer_clients", "transfer_summary", "transfer_export", "transfer_import",
}


class EveryPageIsReachableTests(SimpleTestCase):
    def test_every_route_is_used_by_a_page_or_by_the_code(self):
        """A page nobody links to cannot be found by the person it was built for (SCR-001)."""
        root = Path(settings.BASE_DIR)
        sources = list((root / "web" / "templates").rglob("*.html")) + [
            path for path in (root / "apps").rglob("*.py") if "tests" not in path.parts and path.name != "urls.py"
        ]
        lines = "\n".join(path.read_text(encoding="utf-8") for path in sources).splitlines()
        # Coming back to a page after saving is not a way to find it.
        returns = ("redirect(", "success_url", "return reverse(")
        text = "\n".join(line for line in lines if not any(word in line for word in returns))
        unused = {name for _pattern, name in ROUTES if not re.search(rf"['\"]{name}['\"]", text)}
        self.assertEqual(unused - ROUTES_WITHOUT_A_LINK, set())
