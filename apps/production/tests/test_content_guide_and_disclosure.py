"""The content guide explains each rule (PRO-023); card headers show that they open (PRO-021)."""

from pathlib import Path

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.clients.models import Client, ClientAccess
from apps.core.testing import make_organization, make_owner
from apps.production.models import ContentItem


class ContentGuideTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client_record = Client.objects.create(organization=self.agency, name="Padaria")
        ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=self.owner)
        self.client.force_login(self.owner.user)

    def test_the_form_explains_required_optional_and_planned_date(self):
        response = self.client.get(reverse("content_create"))

        self.assertContains(response, "How content works")
        self.assertContains(response, "Required to save")
        self.assertContains(response, "Optional, now or later")
        self.assertContains(
            response,
            "It can be changed until the piece is published.",
        )

    def test_the_form_states_there_is_no_time_limit_on_editing(self):
        response = self.client.get(reverse("content_create"))

        self.assertContains(response, "There is no time limit")
        self.assertContains(response, "A published piece cannot be edited until its publication is undone.")

    def test_the_form_says_publishing_needs_an_approved_piece(self):
        response = self.client.get(reverse("content_create"))

        self.assertContains(response, "Set on the piece page after the piece is approved.")


class ExpandableCardTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client_record = Client.objects.create(organization=self.agency, name="Padaria")
        ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=self.owner)
        self.client.force_login(self.owner.user)
        self.client.post(reverse("content_create"), {
            "client": self.client_record.pk,
            "title": "Post",
            "networks": ["instagram"],
            "assignees": [self.owner.user.pk],
            "planned_for": "2026-12-20T12:00",
            "formats": ["instagram:static"],
            "caption": "Legenda",
            "media_url": "",
        })
        self.item = ContentItem.objects.get(title="Post")

    def test_every_expandable_card_shows_show_and_hide_hints(self):
        # Planned date, edit text, comments, approval history, tasks (UXC-62) and more actions.
        response = self.client.get(reverse("content_detail", args=[self.item.pk]))

        self.assertEqual(response.content.decode().count('class="disclosure-hint"'), 6)
        self.assertContains(response, 'class="hint-closed">Show<')
        self.assertContains(response, 'class="hint-open">Hide<')

    def test_the_card_headers_stay_closed_by_default(self):
        response = self.client.get(reverse("content_detail", args=[self.item.pk]))

        self.assertContains(response, '<details class="card piece-section piece-activity">')
        self.assertNotContains(response, '<details class="card piece-section piece-activity" open')


class DisclosureSpacingTests(SimpleTestCase):
    """The open 'Edit text' box has breathing room around its form (PRO-021, DSG-015)."""

    def test_the_edit_text_form_has_padding_inside_its_bordered_box(self):
        css = (Path(__file__).resolve().parents[3] / "web" / "static" / "css" / "app.css").read_text(encoding="utf-8")

        self.assertIn(".content-disclosure > .piece-subform { padding: 16px; margin: 0; }", css)

    def test_the_planned_date_hint_switches_to_hide_when_open(self):
        css = (Path(__file__).resolve().parents[3] / "web" / "static" / "css" / "app.css").read_text(encoding="utf-8")

        self.assertIn(".planned-date-panel[open] .hint-closed", css)
        self.assertIn(".planned-date-panel[open] .hint-open", css)
