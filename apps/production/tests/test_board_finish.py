"""Board finish (DLV-036, PRO-032, PRO-033): month folders on Programado and Publicado, and the month filter.

Counts per column are checked here too (the header of every column shows its card count).
The month of a card is read in the company's time zone (G-40), not the viewer's.
"""

import datetime as dt
from zoneinfo import ZoneInfo

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.actors import actor_for
from apps.core.testing import make_membership, make_organization, make_owner
from apps.core.timezones import company_today
from apps.production.board_settings import active_columns
from apps.production.composition import build_content_service
from apps.production.domain.board import ColumnKind
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.domain.states import ContentState
from apps.production.models import ContentItem
from apps.production.planning import FOLDED_BY_MONTH, PlanningFilterForm
from apps.production.tests.board_helpers import board_items
from apps.production.tests.post_data import PLANNED_FOR


def _shift_month(day, months):
    index = day.year * 12 + (day.month - 1) + months
    return dt.date(index // 12, index % 12 + 1, 1)


class BoardMonthFoldersTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client_record = Client.objects.create(organization=self.agency, name="Padaria")
        self.service = build_content_service()
        self.agency.timezone = "America/Sao_Paulo"
        self.today = company_today(self.agency)
        self.this_month = self.today.replace(day=1)
        self.last_month = _shift_month(self.this_month, -1)
        self.client.force_login(self.owner.user)

    def _create(self, title, planned_for=PLANNED_FOR):
        return self.service.create(
            actor_for(self.owner),
            client_id=self.client_record.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=planned_for,
            title=title,
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Legenda"),
        )

    def _place(self, pk, kind, state, **dates):
        column = next(c for c in active_columns(self.agency.pk) if c.kind == kind.value)
        ContentItem.objects.filter(pk=pk).update(column=column, state=state.value, **dates)

    def _column(self, response, kind):
        return next(c for c in response.context["board_columns"] if c["kind"] == kind.value)

    def _noon(self, day):
        # Noon in the company's zone, so the card's date is the same day in any zone.
        return dt.datetime.combine(day, dt.time(12, 0), tzinfo=ZoneInfo(self.agency.timezone)).astimezone(dt.UTC)

    def test_programado_folders_by_scheduled_month_current_open_older_closed(self):
        now_card = self._create("Agora")
        old_card = self._create("Antigo")
        self._place(now_card, ColumnKind.SCHEDULED, ContentState.SCHEDULED,
                    scheduled_for=self._noon(self.this_month + dt.timedelta(days=5)))
        self._place(old_card, ColumnKind.SCHEDULED, ContentState.SCHEDULED,
                    scheduled_for=self._noon(self.last_month + dt.timedelta(days=5)))

        response = self.client.get(reverse("content_board"))

        folders = self._column(response, ColumnKind.SCHEDULED)["folders"]
        self.assertEqual([f["month"] for f in folders], [self.last_month, self.this_month])
        self.assertEqual([f["open"] for f in folders], [False, True])  # PRO-032: older closed, current open
        self.assertEqual([item.title for item in folders[1]["items"]], ["Agora"])
        self.assertContains(response, f'data-month="{self.this_month:%Y-%m}" open')
        self.assertContains(response, f'data-month="{self.last_month:%Y-%m}">')

    def test_publicado_folders_by_publication_date_not_by_planned_date(self):
        card = self._create("Publicado no mês passado", planned_for=self._noon(self.this_month))
        self._place(card, ColumnKind.PUBLISHED, ContentState.PUBLISHED,
                    published_at=self._noon(self.last_month + dt.timedelta(days=2)))

        response = self.client.get(reverse("content_board"))

        folders = self._column(response, ColumnKind.PUBLISHED)["folders"]
        self.assertEqual([f["month"] for f in folders], [self.last_month])
        self.assertFalse(folders[0]["open"])

    def test_a_card_with_no_date_goes_to_an_open_nd_folder(self):
        card = self._create("Sem data")
        self._place(card, ColumnKind.SCHEDULED, ContentState.SCHEDULED, scheduled_for=None)

        response = self.client.get(reverse("content_board"))

        folders = self._column(response, ColumnKind.SCHEDULED)["folders"]
        self.assertEqual(len(folders), 1)
        self.assertIsNone(folders[0]["month"])
        self.assertTrue(folders[0]["open"])

    def test_other_columns_have_no_folders_and_keep_their_count(self):
        self._create("Rascunho")

        response = self.client.get(reverse("content_board"))

        work = next(c for c in response.context["board_columns"] if c["kind"] == ColumnKind.WORK.value)
        self.assertIsNone(work["folders"])
        self.assertEqual(len(work["items"]), 1)  # the header count (PRO-026)

    def test_the_month_is_read_in_the_company_zone(self):
        # 02:00 UTC on the 1st is still the last day of the previous month in São Paulo (UTC-3).
        first_utc = dt.datetime.combine(self.this_month, dt.time(2, 0), tzinfo=dt.UTC)
        card = self._create("Virada")
        self._place(card, ColumnKind.SCHEDULED, ContentState.SCHEDULED, scheduled_for=first_utc)

        response = self.client.get(reverse("content_board"))

        folders = self._column(response, ColumnKind.SCHEDULED)["folders"]
        self.assertEqual([f["month"] for f in folders], [self.last_month])

    def test_folder_keys_are_defined_for_both_folded_kinds_only(self):
        self.assertEqual(set(FOLDED_BY_MONTH), {ColumnKind.SCHEDULED, ColumnKind.PUBLISHED})


class BoardMonthFilterTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.agency.timezone = "America/Sao_Paulo"
        self.agency.save(update_fields=["timezone"])
        self.owner = make_owner(self.agency)
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")
        self.client_record = Client.objects.create(organization=self.agency, name="Padaria")
        self.outsider_client = Client.objects.create(organization=self.agency, name="Outra")
        ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=self.creative)
        self.service = build_content_service()
        self.client.force_login(self.owner.user)

    def _create(self, title, client, planned_for):
        return self.service.create(
            actor_for(self.owner),
            client_id=client.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=planned_for,
            title=title,
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Legenda"),
        )

    def _titles(self, response):
        return sorted(item.title for item in board_items(response))

    def test_the_month_filter_keeps_only_posts_planned_in_that_month(self):
        self._create("Dezembro", self.client_record, dt.datetime(2026, 12, 10, 15, 0, tzinfo=dt.UTC))
        self._create("Janeiro", self.client_record, dt.datetime(2027, 1, 10, 15, 0, tzinfo=dt.UTC))

        response = self.client.get(reverse("content_board"), {"month": "2026-12"})

        self.assertEqual(self._titles(response), ["Dezembro"])
        self.assertTrue(response.context["filters"].active)

    def test_the_month_uses_the_company_zone_at_the_edges(self):
        # 01:00 UTC on 1 Jan 2027 is 31 Dec 2026 in São Paulo.
        self._create("Virada", self.client_record, dt.datetime(2027, 1, 1, 1, 0, tzinfo=dt.UTC))

        dec = self.client.get(reverse("content_board"), {"month": "2026-12"})
        jan = self.client.get(reverse("content_board"), {"month": "2027-01"})

        self.assertEqual(self._titles(dec), ["Virada"])
        self.assertEqual(self._titles(jan), [])

    def test_a_malformed_month_is_refused_by_the_form(self):
        form = PlanningFilterForm({"month": "2026-13"}, membership=self.owner, show_month=True)

        self.assertFalse(form.is_valid())
        self.assertIn("month", form.errors)

    def test_the_calendar_form_has_no_month_field(self):
        form = PlanningFilterForm(membership=self.owner)

        self.assertNotIn("month", form.fields)

    def test_the_client_filter_never_offers_a_client_outside_access(self):
        self.client.force_login(self.creative.user)

        response = self.client.get(reverse("content_board"))

        offered = set(response.context["filters"].fields["client"].queryset.values_list("name", flat=True))
        self.assertEqual(offered, {"Padaria"})
