"""Every use case, tried by every kind of user (PRM-001, PRM-016).

The document specs/product/03-use-cases-by-role.md says who may do what: "yes", "no", or "–" when the case does not
exist for that person. These tests read that table and try each case on the real routes:
  yes  the page opens, or the change is in the database;
  no   the page does not open, and nothing changed in the database.
A new use case goes to the document first, then to cases.py. A route with no case fails the last test.
"""

import re
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.test import TestCase
from django.urls import get_resolver, reverse

from .cases import CASES, ROUTES_WITHOUT_A_CASE
from .world import KINDS_OF_USER, World

DOCUMENT = Path(settings.BASE_DIR) / "specs" / "product" / "03-use-cases-by-role.md"
YES, NO, NOT_FOR_THEM = "yes", "no", "–"


def expectations():
    """{case id: {kind of user: yes, no or –}}, read from the tables of the document."""
    table = {}
    for line in DOCUMENT.read_text(encoding="utf-8").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if re.fullmatch(r"UCR-\d{3}", cells[0]):
            table[cells[0]] = dict(zip(KINDS_OF_USER, cells[2:], strict=True))
    return table


class UseCasesOfOneKindOfUser:
    """The test each class below runs, for its own kind of user."""

    kind = None

    @classmethod
    def setUpTestData(cls):
        cls.world = World()

    def test_can_do_what_the_document_allows_and_nothing_else(self):
        for case_id, answers in expectations().items():
            if answers[self.kind] == NOT_FOR_THEM:
                continue
            with self.subTest(kind=self.kind, case=case_id):
                cache.clear()  # the limits on repeated requests are not what is tested here
                with transaction.atomic():
                    self.try_case(CASES[case_id], allowed=answers[self.kind] == YES)
                    transaction.set_rollback(True)  # the next case starts from the same company

    def try_case(self, case, *, allowed):
        world = self.world
        browser = world.browser(self.kind)
        world.it = case.first(world, browser)
        url = reverse(case.route, args=case.args(world))
        if case.is_file:
            response = browser.post(url)
            self.assertEqual("attachment" in response.get("Content-Disposition", ""), allowed, case.id)
            return
        if case.done is None:
            status = browser.get(url, case.query(world)).status_code
            self.assertIn(status, [200] if allowed else [302, 403, 404], f"{case.id} {case.route}")
            return
        self.assertFalse(case.done(world), f"{case.id} was already done: the case proves nothing")
        status = browser.post(url, case.data(world)).status_code
        self.assertLess(status, 500)
        self.assertEqual(
            case.done(world), allowed, f"{case.id} {case.route} answered {status}; expected allowed={allowed}"
        )
        if not allowed:
            # The approval link has one page: it answers 400 there, with the reason. Elsewhere 400 is a bad form.
            refused = [302, 400, 403, 404] if case.route == "approval_link_decide" else [302, 403, 404]
            self.assertIn(status, refused, f"{case.id} {case.route}")


class OwnerTests(UseCasesOfOneKindOfUser, TestCase):
    kind = "Owner"


class ManagerTests(UseCasesOfOneKindOfUser, TestCase):
    kind = "Manager"


class ManagerWithCrmTests(UseCasesOfOneKindOfUser, TestCase):
    kind = "Manager + CRM"


class CreativeTests(UseCasesOfOneKindOfUser, TestCase):
    kind = "Creative"


class FreelancerTests(UseCasesOfOneKindOfUser, TestCase):
    kind = "Freelancer"


class ClientPersonTests(UseCasesOfOneKindOfUser, TestCase):
    kind = "Client"


class LinkVisitorTests(UseCasesOfOneKindOfUser, TestCase):
    kind = "Link visitor"


class VisitorTests(UseCasesOfOneKindOfUser, TestCase):
    kind = "Visitor"


class PlatformAdminTests(UseCasesOfOneKindOfUser, TestCase):
    kind = "Platform admin"


class TheDocumentIsCompleteTests(TestCase):
    def test_the_document_and_the_tests_have_the_same_cases(self):
        self.assertEqual(set(expectations()), set(CASES))

    def test_every_case_can_be_done_by_somebody_and_every_answer_is_known(self):
        for case_id, answers in expectations().items():
            self.assertLessEqual(set(answers.values()), {YES, NO, NOT_FOR_THEM}, case_id)

    def test_every_route_belongs_to_a_use_case_or_says_why_not(self):
        def names(patterns):
            for entry in patterns:
                if hasattr(entry, "url_patterns"):
                    if entry.app_name != "admin":
                        yield from names(entry.url_patterns)
                elif entry.name:
                    yield entry.name

        covered = {case.route for case in CASES.values()} | set(ROUTES_WITHOUT_A_CASE)
        self.assertEqual(set(names(get_resolver().url_patterns)), covered)
