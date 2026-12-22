"""Flat sidebar and phone bar (DLV-014, NAV-021 to NAV-023).

The list shows only built items the person may open. Content (the piece list) is not in the spec's list,
so it is not in the sidebar either; it stays reachable from the dashboard.
"""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.core.testing import make_membership, make_organization, make_owner


class FlatNavigationTests(TestCase):
    def setUp(self):
        self.organization = make_organization()
        self.owner = make_owner(self.organization)

    def labels(self, response):
        return [i["label"] for g in response.context["navigation_groups"] for i in g["items"]]

    def test_owner_sees_the_built_items_in_spec_order(self):
        self.client.force_login(self.owner.user)
        response = self.client.get(reverse("home"))
        self.assertEqual(
            self.labels(response),
            [
                "Home", "Clients", "CRM", "Finance", "Team", "Agenda", "Brand X-ray", "Board",
                "Approvals", "Calendar", "Boosts", "Reports",
            ],
        )
        self.assertEqual(response.context["navigation_groups"][0]["label"], None)

    # NAV-019: the sidebar lists only the items this person may open.
    def test_creative_sees_no_crm_or_team(self):
        creative = make_membership(self.organization, Role.CREATIVE)
        self.client.force_login(creative.user)
        response = self.client.get(reverse("home"))
        labels = self.labels(response)
        self.assertNotIn("CRM", labels)
        self.assertNotIn("Team", labels)
        self.assertIn("Agenda", labels)
        self.assertIn("Board", labels)

    def test_settings_and_audit_are_in_the_person_menu_not_the_list(self):
        self.client.force_login(self.owner.user)
        response = self.client.get(reverse("home"))
        self.assertNotIn("Settings", self.labels(response))
        self.assertNotIn("Audit log", self.labels(response))
        person = [link["label"] for link in response.context["person_links"]]
        self.assertEqual(person, ["Settings", "Audit log"])
        self.assertContains(response, 'href="' + reverse("audit_log") + '"')

    def test_creative_has_no_settings_or_audit_in_the_person_menu(self):
        creative = make_membership(self.organization, Role.CREATIVE)
        self.client.force_login(creative.user)
        response = self.client.get(reverse("home"))
        self.assertEqual(response.context["person_links"], [])

    # NAV-023: the phone bar is Home, Clients, Calendar, Agenda, More. The 1024 px breakpoint is CSS, not tested here.
    def test_phone_bar_is_home_clients_calendar_agenda_then_more(self):
        self.client.force_login(self.owner.user)
        response = self.client.get(reverse("home"))
        bar = [i["label"] for i in response.context["mobile_navigation"]]
        self.assertEqual(bar, ["Home", "Clients", "Calendar", "Agenda"])
        self.assertContains(response, ">More<")
