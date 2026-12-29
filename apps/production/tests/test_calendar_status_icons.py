"""Calendar entries show their status as an icon and colour, with the full label for screen readers (CAL-013)."""

import datetime as dt
import re
from pathlib import Path

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.clients.models import Client
from apps.core.actors import actor_for
from apps.core.testing import make_organization, make_owner
from apps.production.composition import build_content_service
from apps.production.domain.board import KIND_FOR_STATE, ColumnKind
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.domain.states import ContentState
from apps.production.models import ContentItem
from apps.production.stage_look import CONTENT_STATUS_ICONS
from apps.production.tests.post_data import PLANNED_FOR


class CalendarStatusIconTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria")
        self.month = dt.date(2026, 12, 1)
        self.when = timezone.make_aware(dt.datetime(2026, 12, 15, 10, 0))
        content_id = build_content_service().create(
            actor_for(self.owner),
            client_id=self.bakery.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title="Post de sexta",
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="x"),
        )
        ContentItem.objects.filter(pk=content_id).update(
            state=ContentState.SCHEDULED.value, scheduled_for=self.when
        )
        self.client.force_login(self.owner.user)

    def test_entry_shows_the_status_emoji_and_colour_class(self):
        content = self.client.get(reverse("content_calendar"), {"month": "2026-12"}).content.decode()
        icon, key = CONTENT_STATUS_ICONS[ContentState.SCHEDULED]
        self.assertIn(f'class="event status-{key}', content)
        self.assertIn(f'<span class="event-status" aria-hidden="true">{icon}</span>', content)

    def test_full_status_label_is_kept_for_screen_readers_not_printed_in_the_grid(self):
        content = self.client.get(reverse("content_calendar"), {"month": "2026-12"}).content.decode()
        self.assertIn('<span class="visually-hidden">Scheduled.</span>', content)

    def test_legend_explains_every_icon(self):
        """CAL-015: the calendar legend explains every colour and icon."""
        response = self.client.get(reverse("content_calendar"), {"month": "2026-12"})
        # One entry per piece state, plus the three task statuses (D-133).
        self.assertEqual(len(response.context["legend_content"]), len(ContentState) + 4)
        self.assertContains(response, 'class="calendar-legend"')
        legend_icons = {entry["icon"] for entry in response.context["legend_content"]}
        self.assertTrue({icon for icon, _key in CONTENT_STATUS_ICONS.values()} <= legend_icons)

    def test_every_stage_has_an_icon_and_a_colour(self):
        self.assertEqual(set(CONTENT_STATUS_ICONS), set(ContentState))
        # Work stages share one colour (D-84, DSG-016); every other stage has its own.
        work = {ContentState.DRAFT, ContentState.PLANNED, ContentState.IN_PRODUCTION, ContentState.INTERNAL_REVIEW}
        self.assertEqual({CONTENT_STATUS_ICONS[state][1] for state in work}, {"production"})
        others = [key for state, (_icon, key) in CONTENT_STATUS_ICONS.items() if state not in work]
        self.assertEqual(len(others), len(set(others)))

    def test_calendar_still_hides_the_other_clients_pieces(self):
        outsider = make_owner(make_organization("Outra"))
        other_client = Client.objects.create(organization=outsider.organization, name="Outro")
        other_id = build_content_service().create(
            actor_for(outsider),
            client_id=other_client.pk,
            networks=["instagram"],
            assignee_ids=[outsider.user_id],
            planned_for=PLANNED_FOR,
            title="Segredo",
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="x"),
        )
        ContentItem.objects.filter(pk=other_id).update(state=ContentState.SCHEDULED.value, scheduled_for=self.when)
        content = self.client.get(reverse("content_calendar"), {"month": "2026-12"}).content.decode()
        self.assertNotIn("Segredo", content)


class BoardAndCalendarColoursTests(SimpleTestCase):
    """CAL-015, DSG-016: a board column and the calendar chips of its posts have the same colour."""

    def test_each_column_kind_has_the_colour_of_its_posts_on_the_calendar(self):
        css = (Path(__file__).resolve().parents[3] / "web" / "static" / "css" / "app.css").read_text(encoding="utf-8")
        colours = {}
        for state, kind in KIND_FOR_STATE.items():
            colours.setdefault(kind, set()).add(CONTENT_STATUS_ICONS[state][1])
        for kind in ColumnKind:
            on_the_board = re.search(rf'data-kind="{kind.value}"\] {{ --status: var\(--status-(\w+)\)', css)
            self.assertIsNotNone(on_the_board, kind.value)
            self.assertIn(on_the_board[1], colours[kind])
