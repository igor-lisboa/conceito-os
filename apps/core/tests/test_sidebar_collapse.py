"""The desktop menu can be hidden and the choice is remembered (NAV-008)."""

from pathlib import Path

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.core.testing import make_organization, make_owner

ROOT = Path(__file__).resolve().parents[3] / "web"


class SidebarCollapseMarkupTests(TestCase):
    def setUp(self):
        self.owner = make_owner(make_organization())
        self.client.force_login(self.owner.user)

    def test_the_workspace_has_a_labelled_menu_toggle_with_both_labels(self):
        response = self.client.get(reverse("home"))

        self.assertContains(response, "data-sidebar-toggle")
        self.assertContains(response, 'data-hide-label="Hide menu"')
        self.assertContains(response, 'data-show-label="Show menu"')

    def test_the_head_script_restores_a_closed_menu_before_paint(self):
        response = self.client.get(reverse("home"))

        self.assertContains(response, 'localStorage.getItem("conceito-sidebar") === "collapsed"')

    def test_public_pages_have_no_menu_toggle(self):
        self.client.logout()
        response = self.client.get(reverse("landing"))

        self.assertNotContains(response, "data-sidebar-toggle")


class SidebarCollapseStylesheetTests(SimpleTestCase):
    def setUp(self):
        self.css = (ROOT / "static" / "css" / "app.css").read_text(encoding="utf-8")
        self.js = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")

    def test_collapsed_menu_frees_the_work_area_only_on_desktop(self):
        self.assertIn("html.sidebar-collapsed .workspace { padding-left: 0; }", self.css)
        self.assertIn("html.sidebar-collapsed .workspace .sidebar", self.css)

    def test_the_choice_is_saved_and_the_label_follows_it(self):
        self.assertIn('localStorage.setItem("conceito-sidebar"', self.js)
        self.assertIn("sidebarToggle.dataset.showLabel", self.js)
