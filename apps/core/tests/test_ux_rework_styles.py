"""UX rework items from the open list (UXC-37, UXC-40, UXC-52, UXC-53, UXC-54; delivery plan DLV-219, DLV-223, DLV-224).

The stylesheet rules are checked in the CSS file itself, as the breadcrumb tests do. The links panel is checked on the
approvals page.
"""

import re
from pathlib import Path

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.clients.models import Client
from apps.core.testing import make_organization, make_owner

CSS = Path(__file__).resolve().parents[3] / "web" / "static" / "css" / "app.css"


def rule(css, selector):
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert match, f"no rule for {selector}"
    return match.group(1)


class CalendarStyleTests(SimpleTestCase):
    def setUp(self):
        self.css = CSS.read_text(encoding="utf-8")

    def test_the_calendar_scrolls_inside_its_own_area(self):
        # UXC-37: the grid does not overflow the page; the shell scrolls sideways.
        self.assertIn("overflow-x: auto", rule(self.css, ".calendar-shell"))

    def test_task_labels_are_readable_and_not_uppercase(self):
        # UXC-40: labels at 12 px or more, weekday names not uppercase, no letter spacing.
        self.assertRegex(rule(self.css, ".calendar-grid .event"), r"font-size: var\(--text-12\)")
        header = rule(self.css, ".calendar-grid th")
        self.assertNotIn("uppercase", header)
        self.assertIn("letter-spacing: 0", header)

    def test_today_is_a_filled_pill_in_the_grid(self):
        # UXC-54: today's day number stands out; the text is the surface colour on the link colour.
        pill = rule(self.css, ".calendar-grid td.today .day-number")
        self.assertIn("background: var(--color-link)", pill)
        self.assertIn("color: var(--color-surface)", pill)

    def test_the_today_button_keeps_its_label_width(self):
        # UXC-54: the 36 px square applies to the arrows only, so "Today" is not squeezed.
        self.assertIn('.month-nav > .button[aria-label]', self.css)
        self.assertNotRegex(self.css, r"\n\.month-nav \.button \{")


class TabStyleTests(SimpleTestCase):
    def test_the_current_view_is_marked_like_a_tab(self):
        # UXC-52: Grid and List look like tabs; the current one has a bar under it.
        css = CSS.read_text(encoding="utf-8")
        current = rule(css, '.review-view a[aria-current="page"]')
        self.assertIn("border-bottom: 3px solid", current)


class LinksPanelTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        Client.objects.create(organization=self.agency, name="Padaria")
        self.client.force_login(self.owner.user)

    def test_each_client_row_has_one_action_and_opens_the_client(self):
        # D-171 (was UXC-53): the client, the status in words and one button, "Create link" or "Copy link".
        client = Client.objects.get()
        url = reverse("team_approvals")
        response = self.client.get(url)

        self.assertContains(response, reverse("client_detail", args=[client.pk]))
        self.assertContains(response, "No link")
        self.assertContains(response, "Create link")

        created = self.client.post(
            reverse("client_approval_link", args=[client.pk]), {"action": "create", "next": url}, follow=True
        )

        self.assertEqual(created.request["PATH_INFO"], url)
        self.assertContains(created, "Link active")
        self.assertContains(created, "data-copy-value=")


class NavigationItemTests(TestCase):
    """UXC-55: Boosts has its own icon. UXC-43: the client choice is inside the Brand X-ray page, not a menu item."""

    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client.force_login(self.owner.user)

    def test_the_boosts_menu_item_uses_the_boost_icon(self):
        html = self.client.get(reverse("home")).content.decode()

        link = re.search(r'<a class="nav-link[^"]*" href="/boosts/".*?</a>', html, re.S)
        self.assertIsNotNone(link)
        self.assertIn("#icon-boost", link.group(0))

    def test_the_brand_xray_page_has_no_client_picker(self):
        response = self.client.get(reverse("brand_xray"))

        self.assertRedirects(response, reverse("client_list"))


class PhoneTouchTargetTests(SimpleTestCase):
    """NFR-011: controls that were under 44 px tall on a phone are 44 px in the phone block."""

    def setUp(self):
        self.css = CSS.read_text(encoding="utf-8")

    def phone_block(self):
        start = self.css.index("/* Phone touch targets (NFR-011")
        return self.css[start:]

    def test_the_month_arrows_are_44_px_on_phones(self):
        self.assertIn(
            ".month-nav > .button[aria-label] { width: 44px; height: 44px; min-height: 44px; }", self.phone_block()
        )

    def test_the_view_tabs_and_filter_buttons_are_44_px_tall_on_phones(self):
        block = self.phone_block()
        self.assertIn(".view-switcher a", block)
        self.assertIn(".filters .button, .filters button { min-height: 44px; height: 44px; }", block)

    def test_the_phone_block_sits_inside_a_phone_breakpoint(self):
        block = self.phone_block()
        self.assertTrue(block.startswith("/* Phone touch targets (NFR-011"))
        self.assertIn("@media (max-width: 640px)", block)
