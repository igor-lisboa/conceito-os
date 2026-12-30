"""A company with no data yet: every page opens and says so in words (SCR-001, the empty state).

The other states of SCR-001 have their own tests: loading in test_sending_state.py, errors and "no permission" in
test_error_pages.py, and who is refused where in use_cases/.
"""

import re

from django.test import TestCase
from django.urls import NoReverseMatch, get_resolver, reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.testing import make_membership, make_organization, make_owner

# Words that tell the person there is nothing here yet.
NOTHING_YET = re.compile(r"\bNo \w+|Nothing |N/D|Choose a|Choose the|nothing yet", re.IGNORECASE)
# Pages with no list to be empty: they show a fixed text.
FIXED_TEXT = {
    "landing", "contact", "login", "password_reset", "password_reset_done", "password_reset_complete", "mfa_verify",
    "portal_contact",
}


def route_names(patterns):
    for pattern in patterns:
        if hasattr(pattern, "url_patterns"):
            if getattr(pattern, "app_name", None) != "admin":
                yield from route_names(pattern.url_patterns)
        elif pattern.name:
            yield pattern.name


class EmptyStateTests(TestCase):
    def setUp(self):
        self.agency = make_organization()

    def pages(self, membership):
        """(route name, text of the page) for every page this person opens without choosing a record."""
        self.client.force_login(membership.user)
        for name in sorted(set(route_names(get_resolver().url_patterns)) - FIXED_TEXT):
            try:
                response = self.client.get(reverse(name))
            except NoReverseMatch:
                continue
            if response.status_code != 200 or "html" not in response.get("Content-Type", ""):
                continue
            html = response.content.decode()
            main = re.search(r"<main.*?</main>", html, re.DOTALL)
            yield name, main.group(0) if main else html

    def check(self, membership, *, at_least):
        checked = 0
        for name, html in self.pages(membership):
            checked += 1
            if re.search(r'<form method="post"', html):
                continue  # a form is there to be filled in
            with self.subTest(page=name):
                self.assertRegex(re.sub(r"<[^>]+>", " ", html), NOTHING_YET)
        self.assertGreaterEqual(checked, at_least)

    def test_every_page_of_the_team_says_when_there_is_nothing(self):
        self.check(make_owner(self.agency), at_least=30)

    def test_every_page_of_the_portal_says_when_there_is_nothing(self):
        client_person = make_membership(self.agency, Role.CLIENT)
        bakery = Client.objects.create(organization=self.agency, name="Padaria")
        ClientAccess.objects.create(organization=self.agency, client=bakery, membership=client_person)
        self.check(client_person, at_least=4)
