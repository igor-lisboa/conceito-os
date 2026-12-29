"""Shared parts of the end-to-end tests (DLV-200, D-111): the real pages, in a real browser, on a test database.

Run them with `python manage.py test e2e --pattern="flow_*.py" --settings=config.settings.e2e`. The files are
named flow_*.py so the normal test run, which looks for test*.py, does not need a browser.

These tests cover what the other tests cannot: scripts, taps, drags, questions and page width. Rules are tested in
each app, not here.
"""

import os

from django.conf import settings
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.cache import cache
from django.test import Client as HttpClient
from playwright.sync_api import expect, sync_playwright

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.actors import actor_for
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.composition import build_content_service
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.domain.states import ContentState
from apps.production.models import ContentItem
from apps.production.tests.post_data import PLANNED_FOR

DESKTOP = {"width": 1366, "height": 850}
PHONE = {"width": 360, "height": 740}  # the narrowest phone we support
TIMEOUT_MS = 10_000


class BrowserTestCase(StaticLiveServerTestCase):
    """One browser for the class; each test gets clean data, clean limits and its own browser contexts."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Playwright's sync API runs an event loop in this thread, and Django then refuses database calls. Each
        # call here still runs one after the other, so it is safe.
        os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch()
        cls.addClassCleanup(cls.browser.close)
        expect.set_options(timeout=TIMEOUT_MS)

    def setUp(self):
        cache.clear()
        self.page_errors = []
        self.agency = make_organization("Agência Sol")
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria", approval_without_login=True)
        self.approver = make_membership(self.agency, Role.CLIENT, username="cliente")
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=self.approver)

    def open_browser(self, membership=None, size=DESKTOP, **options):
        """A page in its own browser context, already signed in as this person. Without one, a visitor."""
        context = self.browser.new_context(
            viewport=size, locale="en-US", base_url=self.live_server_url, reduced_motion="reduce", **options
        )
        self.addCleanup(context.close)
        context.set_default_timeout(TIMEOUT_MS)
        if membership is not None:
            http = HttpClient()
            http.force_login(membership.user)
            context.add_cookies([{
                "name": settings.SESSION_COOKIE_NAME, "value": http.cookies[settings.SESSION_COOKIE_NAME].value,
                "url": self.live_server_url,
            }])
        page = context.new_page()
        page.on("pageerror", lambda error: self.page_errors.append(f"{page.url}: {error}"))
        page.on("response", lambda answer: answer.status >= 500 and self.page_errors.append(
            f"{answer.status} {answer.url}"
        ))
        return page

    def tearDown(self):
        # No script error and no server error in any test, whatever the test was about.
        self.assertEqual(self.page_errors, [])

    def create_post(self, title="Pão de queijo", state=ContentState.DRAFT):
        """A post of the bakery, taken by the service to a work stage, to the client's review or approved."""
        service, owner = build_content_service(), actor_for(self.owner)
        content_id = service.create(
            owner, client_id=self.bakery.pk, networks=["instagram"], assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR, title=title, content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Quentinho às 7h"),
        )
        steps = [ContentState.PLANNED, ContentState.IN_PRODUCTION, ContentState.INTERNAL_REVIEW]
        if state in (ContentState.CLIENT_REVIEW, ContentState.APPROVED):
            for step in steps:
                service.move_to(owner, content_id, step)
            service.decide_internal(owner, content_id, approve=True, comment="")
            if state is ContentState.APPROVED:
                service.decide_client(actor_for(self.approver), content_id, approve=True)
        elif state in steps:
            for step in steps[: steps.index(state) + 1]:
                service.move_to(owner, content_id, step)
        return ContentItem.objects.get(pk=content_id)

    def state_of(self, post):
        return ContentItem.objects.values_list("state", flat=True).get(pk=post.pk)
