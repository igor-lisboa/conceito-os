"""Breadcrumbs on desktop deep pages (SCR-001; UXC-27): every crumb opens the page it names.

The trail is rendered for the owner on the client, post, boost and task pages. The last crumb is the
current page and has no link. The trail is hidden below 1024 px by the stylesheet (checked in CSS).
"""

import datetime as dt
import re
from pathlib import Path

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.boosts.models import Boost
from apps.clients.models import Client
from apps.core.actors import actor_for
from apps.core.testing import make_membership, make_organization, make_owner
from apps.crm.models import Lead
from apps.production.composition import build_content_service
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.tests.post_data import PLANNED_FOR
from apps.tasks.models import Task

DUE = dt.date(2030, 5, 10)
CSS = Path(__file__).resolve().parents[3] / "web" / "static" / "css" / "app.css"


class BreadcrumbBase(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.client.force_login(self.owner.user)

    def trail_links(self, response):
        html = response.content.decode()
        block = re.search(r'<nav class="breadcrumbs".*?</nav>', html, re.S)
        self.assertIsNotNone(block, "no breadcrumbs on the page")
        return re.findall(r'<a href="([^"]+)"', block.group(0)), block.group(0)


class DeepPageTrailTests(BreadcrumbBase):
    """UXC-27 (partly, 2026-12-23): the post edit, lead, lead edit and new finance entry pages have a trail."""

    def test_the_post_edit_trail_opens_the_list_and_the_post(self):
        piece = build_content_service().create(
            actor_for(self.owner),
            client_id=self.bakery.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title="Post da padaria",
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Legenda", media_url=""),
        )

        links, block = self.trail_links(self.client.get(reverse("content_edit", args=[piece])))

        self.assertEqual(links, [reverse("content_list"), reverse("content_detail", args=[piece])])
        self.assertIn("Post da padaria", block)

    def test_the_lead_trail_and_the_lead_edit_trail(self):
        lead = Lead.objects.create(organization=self.agency, name="Clínica Sorriso")

        links, _ = self.trail_links(self.client.get(reverse("lead_detail", args=[lead.pk])))
        self.assertEqual(links, [reverse("lead_board")])

        links, _ = self.trail_links(self.client.get(reverse("lead_edit", args=[lead.pk])))
        self.assertEqual(links, [reverse("lead_board"), reverse("lead_detail", args=[lead.pk])])

    def test_the_new_finance_entry_trail_opens_the_finance_list(self):
        links, _ = self.trail_links(self.client.get(reverse("finance_entry_create")))

        self.assertEqual(links, [reverse("finance_entries")])


class BackLinkTests(BreadcrumbBase):
    """Decision 12A: a Back link next to the title goes to the parent page, on every size."""

    def test_the_client_page_has_a_back_link_to_the_client_list_outside_the_trail(self):
        response = self.client.get(reverse("client_detail", args=[self.bakery.pk]))

        html = response.content.decode()
        self.assertContains(response, f'class="page-back" href="{reverse("client_list")}"')
        back = re.search(r'<a class="page-back"', html)
        nav = html.index('<nav class="breadcrumbs"')
        self.assertLess(back.start(), nav)

    def test_the_list_page_has_no_back_link(self):
        response = self.client.get(reverse("client_list"))

        self.assertNotContains(response, 'class="page-back"')


class BreadcrumbTests(BreadcrumbBase):
    """Client, post, boost and task pages."""

    def test_the_client_page_trail_opens_the_client_list(self):
        response = self.client.get(reverse("client_detail", args=[self.bakery.pk]))

        links, block = self.trail_links(response)

        self.assertEqual(links, [reverse("client_list")])
        self.assertEqual(self.client.get(links[0]).status_code, 200)
        self.assertIn('aria-current="page"', block)

    def test_the_post_page_trail_opens_the_content_list(self):
        piece = build_content_service().create(
            actor_for(self.owner),
            client_id=self.bakery.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title="Post da padaria",
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Legenda", media_url=""),
        )

        links, _ = self.trail_links(self.client.get(reverse("content_detail", args=[piece])))

        self.assertEqual(links, [reverse("content_list")])
        self.assertEqual(self.client.get(links[0]).status_code, 200)

    def test_the_boost_page_trail_opens_the_boost_list(self):
        boost = Boost.objects.create(organization=self.agency, client=self.bakery, date=DUE)

        links, _ = self.trail_links(self.client.get(reverse("boosts_edit", args=[boost.pk])))

        self.assertEqual(links, [reverse("boosts_list")])
        self.assertEqual(self.client.get(links[0]).status_code, 200)

    def test_the_task_page_trail_opens_the_agenda(self):
        task = Task.objects.create(
            organization=self.agency, client=self.bakery, title="Gravar", owner=self.owner.user, due_date=DUE
        )

        links, _ = self.trail_links(self.client.get(reverse("task_edit", args=[task.pk])))

        self.assertEqual(links, [reverse("content_calendar")])
        self.assertEqual(self.client.get(links[0]).status_code, 200)



class TeamAndClientEditBreadcrumbTests(BreadcrumbBase):
    def test_the_team_edit_trail_opens_the_team_list(self):
        person = make_membership(self.agency, Role.CREATIVE, username="criativa-teste")

        links, _ = self.trail_links(self.client.get(reverse("team_edit", args=[person.pk])))

        self.assertEqual(links, [reverse("team_list"), reverse("team_profile", args=[person.pk])])
        for link in links:
            self.assertEqual(self.client.get(link).status_code, 200)

    def test_the_team_profile_trail_opens_the_team_list(self):
        person = make_membership(self.agency, Role.CREATIVE, username="criativa-perfil")

        links, _ = self.trail_links(self.client.get(reverse("team_profile", args=[person.pk])))

        self.assertEqual(links, [reverse("team_list")])

    def test_the_client_edit_trail_opens_the_client_and_the_list(self):
        links, _ = self.trail_links(self.client.get(reverse("client_edit", args=[self.bakery.pk])))

        self.assertEqual(links, [reverse("client_list"), reverse("client_detail", args=[self.bakery.pk])])
        for url in links:
            self.assertEqual(self.client.get(url).status_code, 200)


class BreadcrumbStyleTests(SimpleTestCase):
    def test_the_trail_is_shown_on_desktop_only(self):
        css = CSS.read_text(encoding="utf-8")

        self.assertIn(".breadcrumbs { display: none; }", css)
        self.assertIn("  .breadcrumbs { display: block; }", css)
