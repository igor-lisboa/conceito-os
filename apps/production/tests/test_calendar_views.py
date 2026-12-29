"""The content calendar's views: month grid with "+N more" and a day pop-up, week (Sunday to Saturday),
five days, the phone agenda, and the company's day boundaries (CAL-011, CAL-014 to CAL-019, D-73)."""

import datetime as dt
from zoneinfo import ZoneInfo

from django.test import TestCase
from django.urls import reverse

from apps.clients.models import Client
from apps.core.testing import make_organization, make_owner
from apps.production.domain.content import ContentFormat, Network
from apps.production.domain.states import ContentState
from apps.production.models import ContentItem, ContentNetwork, ContentVersion

# 2030-03-13 is a Wednesday, so the Sunday-to-Saturday week is 10 to 16 March.
ZONE = ZoneInfo("America/Sao_Paulo")


class CalendarViewsTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.agency.timezone = "America/Sao_Paulo"
        self.agency.save(update_fields=["timezone"])
        self.owner = make_owner(self.agency)
        self.padaria = Client.objects.create(organization=self.agency, name="Padaria")
        self.loja = Client.objects.create(organization=self.agency, name="Loja")
        self.client.force_login(self.owner.user)

    def piece(self, title, when, client=None, state=ContentState.SCHEDULED.value, **version):
        item = ContentItem.objects.create(
            organization=self.agency, client=client or self.padaria, title=title,
            content_format=ContentFormat.FEED.value, state=state,
            **({"scheduled_for": when} if state == ContentState.SCHEDULED.value else {"planned_for": when}),
        )
        ContentNetwork.objects.create(organization=self.agency, content=item, network=Network.INSTAGRAM.value)
        if version:
            ContentVersion.objects.create(organization=self.agency, content=item, number=1, **version)
        return item

    def at(self, day, hour=12, minute=0):
        return dt.datetime(day.year, day.month, day.day, hour, minute, tzinfo=ZONE)

    def view(self, **params):
        """The calendar open on the bakery, or on the client given (CAL-045)."""
        return self.client.get(reverse("content_calendar"), {"client": self.padaria.pk, **params})

    def shown_titles(self, response):
        cells = response.context["days"] if "days" in response.context else [
            cell for week in response.context["weeks"] for cell in week
        ]
        return {item.title for cell in cells for item in cell["items"]}

    def cells(self, response):
        return {cell["date"]: {item.title for item in cell["items"]} for cell in response.context["days"]}

    # The client comes first (CAL-045, D-172)

    def test_nothing_loads_before_a_client_is_chosen(self):
        self.piece("Da padaria", self.at(dt.date(2030, 3, 14)))

        for client in ("", "x", Client.objects.create(organization=make_organization("Outra"), name="De fora").pk):
            response = self.view(month="2030-03", client=client)
            self.assertContains(response, "Choose a client to open its calendar")
            self.assertNotContains(response, "Da padaria")
            self.assertEqual(self.shown_titles(response), set())

    def test_the_agencys_own_calendar_has_no_client_posts_and_keeps_the_choice_when_the_month_changes(self):
        self.piece("Da padaria", self.at(dt.date(2030, 3, 14)))

        response = self.view(month="2030-03", client="agency")

        self.assertNotContains(response, "Da padaria")
        self.assertIn("client=agency", response.context["next_url"])

    def test_each_day_says_how_many_items_it_has_and_opens_them(self):
        for index in range(2):
            self.piece(f"Post {index}", self.at(dt.date(2030, 3, 14), 9 + index))

        response = self.view(month="2030-03")

        self.assertContains(response, '<span class="day-count">2</span>', count=1)
        self.assertContains(response, 'aria-label="14 March. Posts and tasks: 2"')
        self.assertContains(response, 'data-day-dialog="day-2030-03-14"')

    def test_clearing_the_other_filters_keeps_the_client(self):
        response = self.view(month="2030-03", network="instagram")

        self.assertIn(f"client={self.padaria.pk}", response.context["clear_url"])
        self.assertNotIn("network", response.context["clear_url"])

    # Month grid (CAL-014, CAL-016)

    def test_a_day_with_more_than_three_posts_shows_plus_n_more_and_a_pop_up_lists_them_all(self):
        for index in range(5):
            self.piece(f"Post {index}", self.at(dt.date(2030, 3, 14), 9 + index))

        response = self.view(month="2030-03")

        self.assertContains(response, "+2 more")
        self.assertContains(response, 'id="day-2030-03-14"')
        cell = next(cell for week in response.context["weeks"] for cell in week if cell["date"] == dt.date(2030, 3, 14))
        self.assertEqual(len(cell["shown"]), 3)
        self.assertEqual(len(cell["items"]), 5)

    def test_the_pop_up_shows_a_read_only_preview_with_the_latest_caption_and_media_link(self):
        item = self.piece(
            "Post com legenda", self.at(dt.date(2030, 3, 14)),
            caption="Legenda antiga", media_url="https://example.com/antiga",
        )
        ContentVersion.objects.create(
            organization=self.agency, content=item, number=2, caption="Legenda nova",
            media_url="https://example.com/nova",
        )

        response = self.view(month="2030-03")

        self.assertContains(response, "Legenda nova")
        self.assertContains(response, "https://example.com/nova")
        self.assertNotContains(response, "Legenda antiga")

    def test_missing_caption_or_media_link_shows_n_d_in_the_pop_up(self):
        self.piece("Sem legenda", self.at(dt.date(2030, 3, 14)))

        response = self.view(month="2030-03")

        self.assertContains(response, "N/D")

    def test_a_planned_piece_without_a_schedule_shows_on_its_planned_day(self):
        self.piece("Planejado", self.at(dt.date(2030, 3, 20)), state=ContentState.PLANNED.value)

        response = self.view(month="2030-03")

        self.assertIn("Planejado", self.shown_titles(response))
        self.assertIn("Planned:", response.content.decode())

    # Week view (CAL-017)

    def test_the_week_view_runs_from_sunday_to_saturday(self):
        response = self.view(view="week", date="2030-03-13")

        self.assertEqual(response.context["first"], dt.date(2030, 3, 10))
        self.assertEqual(response.context["last"], dt.date(2030, 3, 16))
        self.assertEqual(len(response.context["days"]), 7)
        self.assertEqual(response.context["days"][0]["date"].weekday(), 6)

    def test_the_week_view_shows_its_own_days_and_not_the_neighbouring_weeks(self):
        self.piece("Domingo", self.at(dt.date(2030, 3, 10)))
        self.piece("Sabado", self.at(dt.date(2030, 3, 16)))
        self.piece("Sabado passado", self.at(dt.date(2030, 3, 9)))
        self.piece("Domingo seguinte", self.at(dt.date(2030, 3, 17)))

        response = self.view(view="week", date="2030-03-13")

        self.assertEqual(self.shown_titles(response), {"Domingo", "Sabado"})

    def test_the_week_view_lists_every_post_of_a_day_without_a_pop_up(self):
        for index in range(5):
            self.piece(f"Dia {index}", self.at(dt.date(2030, 3, 13), 9 + index))

        response = self.view(view="week", date="2030-03-13")

        self.assertEqual(len(self.cells(response)[dt.date(2030, 3, 13)]), 5)
        self.assertNotContains(response, "+2 more")

    # Five-day view (CAL-018)

    def test_the_five_day_view_shows_two_days_before_and_two_after(self):
        self.piece("Antes demais", self.at(dt.date(2030, 3, 11)))
        self.piece("Dois antes", self.at(dt.date(2030, 3, 12)))
        self.piece("Hoje", self.at(dt.date(2030, 3, 14)))
        self.piece("Dois depois", self.at(dt.date(2030, 3, 16)))
        self.piece("Depois demais", self.at(dt.date(2030, 3, 17)))

        response = self.view(view="five", date="2030-03-14")

        self.assertEqual(response.context["first"], dt.date(2030, 3, 12))
        self.assertEqual(response.context["last"], dt.date(2030, 3, 16))
        self.assertEqual(self.shown_titles(response), {"Dois antes", "Hoje", "Dois depois"})

    def test_the_five_day_window_crosses_the_month_end(self):
        self.piece("Abril", self.at(dt.date(2030, 4, 1)))

        response = self.view(view="five", date="2030-03-31")

        self.assertIn("Abril", self.shown_titles(response))
        self.assertNotIn("Abril", self.shown_titles(self.view(month="2030-03")))

    def test_previous_and_next_in_the_five_day_view_move_by_five_days(self):
        response = self.view(view="five", date="2030-03-14")

        self.assertIn("date=2030-03-09", response.context["previous_url"])
        self.assertIn("date=2030-03-19", response.context["next_url"])

    def test_the_week_view_moves_by_seven_days(self):
        response = self.view(view="week", date="2030-03-13")

        self.assertIn("date=2030-03-06", response.context["previous_url"])
        self.assertIn("date=2030-03-20", response.context["next_url"])

    # Time zone (D-89): the day boundaries are the company's zone

    def test_a_piece_is_placed_on_the_company_day_not_the_utc_day(self):
        # 02:30 UTC on the 14th is 23:30 on the 13th in São Paulo.
        self.piece("Tarde da noite", dt.datetime(2030, 3, 14, 2, 30, tzinfo=dt.UTC))

        response = self.view(view="five", date="2030-03-14")

        cells = self.cells(response)
        self.assertEqual(cells[dt.date(2030, 3, 13)], {"Tarde da noite"})
        self.assertEqual(cells[dt.date(2030, 3, 14)], set())

    # Filters (CAL-019): they stay in the URL when the view changes

    def test_the_client_filter_is_kept_when_the_view_changes(self):
        response = self.view(view="week", date="2030-03-13", client=self.padaria.pk)

        options = {option["key"]: option["url"] for option in response.context["view_options"]}
        self.assertIn(f"client={self.padaria.pk}", options["month"])
        self.assertIn(f"client={self.padaria.pk}", options["five"])
        self.assertIn("view=five", options["five"])

    def test_the_client_filter_only_shows_that_clients_pieces_in_the_week(self):
        self.piece("Da padaria", self.at(dt.date(2030, 3, 13)))
        self.piece("Da loja", self.at(dt.date(2030, 3, 13)), client=self.loja)

        response = self.view(view="week", date="2030-03-13", client=self.padaria.pk)

        self.assertEqual(self.shown_titles(response), {"Da padaria"})

    def test_the_client_filter_is_visible_and_the_other_filters_sit_under_more_filters(self):
        response = self.view(view="week", date="2030-03-13")

        self.assertContains(response, "More filters")
        self.assertEqual(list(response.context["filters"].fields)[0], "client")
        self.assertNotIn("state", response.context["filters"].fields)

    def test_the_view_switch_marks_the_current_view(self):
        response = self.view(view="week", date="2030-03-13")

        current = [option["key"] for option in response.context["view_options"] if option["current"]]
        self.assertEqual(current, ["week"])

    def test_the_default_view_is_the_month_grid(self):
        response = self.view(month="2030-03")

        self.assertEqual(response.context["view"], "month")
        self.assertIn("weeks", response.context)

    def test_an_unknown_view_falls_back_to_the_month_grid(self):
        response = self.view(view="year", month="2030-03")

        self.assertEqual(response.context["view"], "month")

    def test_the_week_view_with_no_pieces_shows_the_empty_state(self):
        response = self.view(view="week", date="2030-03-13")

        self.assertContains(response, "Nothing scheduled in this period.")
