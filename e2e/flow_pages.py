"""Sign-in, and every main page on the narrowest phone: no sideways scroll and no script error (NFR-010; DLV-200)."""

from django.urls import reverse
from playwright.sync_api import expect

from apps.production.domain.states import ContentState

from .base import PHONE, BrowserTestCase

TEAM_PAGES = [
    "home", "client_list", "client_create", "content_board", "content_list", "content_create", "content_calendar",
    "team_approvals", "lead_board", "lead_create", "finance_entries", "finance_entry_create", "finance_categories",
    "boosts_list", "boosts_create", "report", "team_list", "team_invite", "organization_settings", "account",
    "notification_list", "notification_settings", "task_create",
]
CLIENT_PAGES = [
    "portal_list", "portal_calendar", "portal_results", "portal_files", "portal_contact", "account",
    "notification_list",
]


class PageFlow(BrowserTestCase):
    def assert_fits(self, page, name, args=()):
        with self.subTest(page=name):
            answer = page.goto(reverse(name, args=args))
            self.assertEqual(answer.status, 200)
            # The page clips what is too wide (NFR-053), which would hide the fault from this check.
            page.add_style_tag(content="html, body { overflow-x: visible !important; }")
            extra = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            self.assertLessEqual(extra, 0, "the page scrolls sideways")

    def test_a_person_signs_in_and_reaches_their_own_start_page(self):
        """AUTH-001, AUTH-005."""
        for person, start in ((self.owner, "home"), (self.approver, "portal_list")):
            page = self.open_browser()
            page.goto(reverse("login"))
            page.fill("#id_username", person.user.email)
            page.fill("#id_password", "senha-de-teste-123")
            page.locator("main form button[type=submit]").click()
            page.wait_for_url(f"**{reverse(start)}")
            expect(page.locator("h1").first).to_be_visible()

    # NAV-004, NAV-012, PRO-059 (the board scrolls inside its own area)
    def test_the_teams_pages_fit_a_phone(self):
        post = self.create_post(state=ContentState.CLIENT_REVIEW)
        page = self.open_browser(self.owner, PHONE)
        for name in TEAM_PAGES:
            self.assert_fits(page, name)
        for name in ("content_detail", "content_edit"):
            self.assert_fits(page, name, [post.pk])
        for name in ("client_detail", "client_edit", "client_edit_admin", "client_edit_networks"):
            self.assert_fits(page, name, [self.bakery.pk])

    def test_the_clients_pages_fit_a_phone(self):
        self.create_post(state=ContentState.CLIENT_REVIEW)
        page = self.open_browser(self.approver, PHONE)
        for name in CLIENT_PAGES:
            self.assert_fits(page, name)
