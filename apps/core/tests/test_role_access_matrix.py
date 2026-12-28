"""Who may view or change what, per role, checked on the real routes (PRM matrix, SEC-017, PRM-012).

The expectations come from the matrix in specs/product/01-roles-permissions.md, not from the code. A row that
fails is either a bug in the code or a gap in the spec: report it, do not change the expectation to match.

Outcomes, per role and route:
  "allow"      the page answers 200 (GET), or the action is not refused (POST: not 403).
  "deny"       the person is refused: 302 to sign-in or the portal, 403 forbidden. Never 200.
  "not_found"  another client's record: exactly 404 (the client wall, G-13, G-24).
  None         not asserted: the spec does not say, or the rule is still open. Listed in the report instead.
"""

import unittest
import uuid

from django.test import Client as HttpClient
from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.actors import actor_for
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.composition import build_content_service
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.tests.post_data import PLANNED_FOR

ALLOW, DENY, NOT_FOUND = "allow", "deny", "not_found"

ROLES = ["owner", "manager", "creative", "freelancer", "creative_clinic", "client", "client_clinic", "visitor"]
INTERNAL = ["owner", "manager", "creative", "freelancer", "creative_clinic"]
SIGNED_IN = ROLES[:-1]


def row(**expected):
    """A row of expectations. Roles not given are not asserted."""
    for role in expected:
        assert role in ROLES, role
    return expected


def all_roles(outcome, **overrides):
    base = {role: outcome for role in ROLES}
    base.update(overrides)
    return base


class RoleAccessMatrixTests(TestCase):
    def setUp(self):
        self.agency = make_organization("Agência Matriz")
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria", approval_without_login=False)
        self.clinic = Client.objects.create(organization=self.agency, name="Clínica")

        self.people = {"owner": self.owner}
        self.people["manager"] = make_membership(self.agency, Role.ACCOUNT_MANAGER, username="matriz-gerente")
        self.people["creative"] = make_membership(self.agency, Role.CREATIVE, username="matriz-criativa")
        self.people["freelancer"] = make_membership(self.agency, Role.FREELANCER, username="matriz-freela")
        self.people["creative_clinic"] = make_membership(self.agency, Role.CREATIVE, username="matriz-criativa-c")
        self.people["client"] = make_membership(self.agency, Role.CLIENT, username="matriz-cliente")
        self.people["client_clinic"] = make_membership(self.agency, Role.CLIENT, username="matriz-cliente-c")
        self.grant(self.people["manager"], self.bakery)
        self.grant(self.people["creative"], self.bakery)
        self.grant(self.people["freelancer"], self.bakery)
        self.grant(self.people["client"], self.bakery)
        self.grant(self.people["creative_clinic"], self.clinic)
        self.grant(self.people["client_clinic"], self.clinic)

        service = build_content_service()
        self.piece = service.create(
            actor_for(self.owner),
            client_id=self.bakery.pk,
            networks=["instagram"],
            assignee_ids=[self.people["creative"].user_id],
            planned_for=PLANNED_FOR,
            title="Pão de queijo",
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Legenda"),
        )

        self.browsers = {}
        for role in ROLES:
            browser = HttpClient()
            if role != "visitor":
                browser.force_login(self.people[role].user)
            self.browsers[role] = browser

    def grant(self, membership, client):
        ClientAccess.objects.create(organization=self.agency, client=client, membership=membership)

    def assert_outcome(self, role, method, name, kwargs, outcome):
        browser = self.browsers[role]
        url = reverse(name, kwargs=kwargs)
        with self.subTest(role=role, method=method, route=name):
            if method == "GET":
                response = browser.get(url)
                status = response.status_code
                if outcome == ALLOW:
                    self.assertEqual(status, 200, f"{role} should see {name} ({status})")
                elif outcome == NOT_FOUND:
                    self.assertEqual(status, 404, f"{role} should get not found on {name} ({status})")
                else:
                    self.assertIn(status, (302, 403, 404), f"{role} should be refused on {name} ({status})")
                    self.assertNotEqual(status, 200)
            else:
                response = browser.post(url, {})
                status = response.status_code
                if outcome == ALLOW:
                    self.assertNotEqual(status, 403, f"{role} should be allowed {name} ({status})")
                else:
                    self.assertIn(status, (302, 403), f"{role} should be refused {name} ({status})")

    def run_cases(self, cases):
        for method, name, kwargs, expected in cases:
            for role, outcome in expected.items():
                if outcome is None:
                    continue
                self.assert_outcome(role, method, name, kwargs, outcome)

    # --- pages -------------------------------------------------------------

    def test_the_dashboard_and_client_lists(self):
        expected = all_roles(DENY, owner=ALLOW, manager=ALLOW, creative=ALLOW, freelancer=ALLOW, creative_clinic=ALLOW)
        self.run_cases([
            ("GET", "home", {}, expected),
            ("GET", "client_list", {}, expected),
        ])

    def test_a_client_record_is_visible_only_to_people_with_access_to_that_client(self):
        bakery = {"pk": self.bakery.pk}
        clinic = {"pk": self.clinic.pk}
        self.run_cases([
            ("GET", "client_detail", bakery, row(
                owner=ALLOW, manager=ALLOW, creative=ALLOW, freelancer=ALLOW,
                creative_clinic=NOT_FOUND, client=DENY, client_clinic=DENY, visitor=DENY,
            )),
            ("GET", "client_detail", clinic, row(
                owner=ALLOW, manager=NOT_FOUND, creative=NOT_FOUND, freelancer=NOT_FOUND,
                creative_clinic=ALLOW, client=DENY, client_clinic=DENY, visitor=DENY,
            )),
        ])

    def test_the_content_board_and_calendar_are_internal_only(self):
        expected = all_roles(DENY, owner=ALLOW, manager=ALLOW, creative=ALLOW, freelancer=ALLOW, creative_clinic=ALLOW)
        self.run_cases([
            ("GET", "content_board", {}, expected),
            ("GET", "content_calendar", {}, expected),
        ])

    def test_a_piece_is_visible_to_its_client_team_and_assignee_only(self):
        piece = {"pk": self.piece}
        self.run_cases([
            ("GET", "content_detail", piece, row(
                owner=ALLOW, manager=ALLOW, creative=ALLOW,
                freelancer=NOT_FOUND,  # not assigned to this piece (freelancers see assigned posts only)
                creative_clinic=NOT_FOUND, client=DENY, client_clinic=DENY, visitor=DENY,
            )),
        ])

    def test_the_crm_pipeline_needs_the_crm_grant(self):
        # Matrix: prospecting is Yes for the owner, and for an account manager only when an owner grants it (D-16).
        expected = all_roles(DENY, owner=ALLOW)
        self.run_cases([("GET", "lead_board", {}, expected)])

    def test_finance_is_for_the_owner_only(self):
        # FIN-007, D-38 (answer 7A): every finance page and action is Capability.MANAGE_FINANCE, held by the owner only.
        expected = all_roles(DENY, owner=ALLOW)
        self.run_cases([
            ("GET", "finance_entries", {}, expected),
            ("GET", "finance_annual", {}, expected),
            ("GET", "finance_cash_flow", {}, expected),
            ("GET", "finance_categories", {}, expected),
            ("GET", "finance_settings", {}, expected),
            ("POST", "finance_opening_balance", {}, expected),
        ])

    def test_boosts_are_for_the_owner_and_account_managers(self):
        # Matrix (BST-009): the owner and the client's account managers. Creatives and freelancers do not.
        expected = all_roles(DENY, owner=ALLOW, manager=ALLOW)
        self.run_cases([("GET", "boosts_list", {}, expected)])

    def test_board_columns_and_the_audit_log_are_for_the_owner_only(self):
        expected = all_roles(DENY, owner=ALLOW)
        self.run_cases([
            ("GET", "board_settings", {}, expected),
            ("GET", "audit_log", {}, expected),
        ])

    def test_team_invitations_and_agency_settings_are_for_the_owner_only(self):
        expected = all_roles(DENY, owner=ALLOW)
        self.run_cases([
            ("GET", "team_invite", {}, expected),
            ("GET", "organization_settings", {}, expected),
            ("POST", "team_invite", {}, expected),
        ])

    def test_approval_links_are_for_the_owner_and_the_clients_account_managers(self):
        # The link route is POST only: creating or regenerating a link. The capability is checked first.
        bakery = {"pk": self.bakery.pk}
        self.run_cases([
            ("POST", "client_approval_link", bakery, row(
                owner=ALLOW, manager=ALLOW, creative=DENY, freelancer=DENY, creative_clinic=DENY,
                client=DENY, client_clinic=DENY, visitor=DENY,
            )),
        ])

    def test_the_approval_queue_is_not_for_clients(self):
        # A freelancer may open the queue; approving is what the matrix forbids (checked by the approve tests).
        self.run_cases([
            ("GET", "team_approvals", {}, row(
                owner=ALLOW, manager=ALLOW, client=DENY, client_clinic=DENY, visitor=DENY,
            )),
        ])

    def test_the_client_portal_is_for_client_people_only(self):
        self.run_cases([
            ("GET", "portal_list", {}, row(
                owner=DENY, manager=DENY, creative=DENY, freelancer=DENY, creative_clinic=DENY,
                client=ALLOW, client_clinic=ALLOW, visitor=DENY,
            )),
        ])

    def test_a_client_sees_their_post_in_the_portal_and_another_clients_post_is_not_found(self):
        piece = {"pk": self.piece}
        self.run_cases([
            ("GET", "portal_detail", piece, row(
                owner=DENY, manager=DENY, creative=DENY, freelancer=DENY, creative_clinic=DENY,
                client=ALLOW, client_clinic=NOT_FOUND, visitor=DENY,
            )),
        ])

    def test_notifications_and_the_account_page_need_a_sign_in_only(self):
        expected = all_roles(DENY, **{role: ALLOW for role in SIGNED_IN})
        self.run_cases([
            ("GET", "notification_list", {}, expected),
            ("GET", "account", {}, expected),
        ])

    def test_the_report_is_for_the_owner_and_account_managers(self):
        self.run_cases([
            ("GET", "report", {}, row(
                owner=ALLOW, manager=ALLOW, client=DENY, client_clinic=DENY, visitor=DENY,
            )),
        ])

    @unittest.expectedFailure
    def test_known_gap_a_freelancer_cannot_read_metrics_by_default(self):
        # Known gap, found by this matrix on 2026-12-22. The matrix says freelancers do not read metrics by default
        # ("Not by default"), but the report answers 200 to a freelancer. Open for Igor: is this a bug or a new
        # per-person flag? Remove the decorator when it is decided and fixed.
        self.run_cases([("GET", "report", {}, row(freelancer=DENY))])

    # --- changes -----------------------------------------------------------

    def test_creating_a_crm_lead_is_for_the_owner_only(self):
        self.run_cases([
            ("POST", "lead_create", {}, row(
                owner=ALLOW, manager=DENY, creative=DENY, freelancer=DENY, creative_clinic=DENY,
                client=DENY, client_clinic=DENY, visitor=DENY,
            )),
        ])

    def test_deleting_a_finance_entry_is_for_the_owner_only(self):
        self.run_cases([
            ("POST", "finance_entry_delete", {"pk": uuid.uuid4()}, row(
                owner=ALLOW, manager=DENY, creative=DENY, freelancer=DENY, creative_clinic=DENY,
                client=DENY, client_clinic=DENY, visitor=DENY,
            )),
        ])

    def test_creating_a_boost_is_for_the_owner_and_account_managers(self):
        self.run_cases([
            ("POST", "boosts_create", {}, row(
                owner=ALLOW, manager=ALLOW, creative=DENY, freelancer=DENY, creative_clinic=DENY,
                client=DENY, client_clinic=DENY, visitor=DENY,
            )),
        ])

    def test_a_client_cannot_open_the_team_editor_of_a_piece(self):
        piece = {"pk": self.piece}
        self.run_cases([
            ("GET", "content_edit", piece, row(
                owner=ALLOW, manager=ALLOW, creative=ALLOW, freelancer=NOT_FOUND,
                creative_clinic=NOT_FOUND, client=DENY, client_clinic=DENY, visitor=DENY,
            )),
        ])

    # --- anonymous ---------------------------------------------------------

    def test_an_anonymous_visitor_is_sent_to_sign_in_from_every_internal_page(self):
        self.run_cases([
            ("GET", "home", {}, row(visitor=DENY)),
            ("GET", "client_list", {}, row(visitor=DENY)),
            ("GET", "content_board", {}, row(visitor=DENY)),
            ("GET", "lead_board", {}, row(visitor=DENY)),
            ("GET", "finance_entries", {}, row(visitor=DENY)),
            ("GET", "portal_list", {}, row(visitor=DENY)),
        ])
        response = self.browsers["visitor"].get(reverse("home"))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('home')}", fetch_redirect_response=False)
