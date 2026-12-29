"""Board drag (DLV-034, PRO-034 to PRO-042): cards move between board columns; the server checks every drop.

The page only offers the drops a person may make; the move endpoint checks them again.
Filters collapse on phones (D-29).
"""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import Role
from apps.clients.models import Client, ClientAccess
from apps.core.actors import actor_for
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.board_settings import active_columns
from apps.production.composition import build_content_service
from apps.production.domain.board import ColumnKind
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.domain.states import ContentState
from apps.production.models import ContentItem
from apps.production.tests.board_helpers import board_items, titles_by_kind
from apps.production.tests.post_data import PLANNED_FOR


class BoardDragScreenTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")
        self.client_record = Client.objects.create(
            organization=self.agency, name="Padaria", client_approval_required=True
        )
        # The creative sees this client; the client has one person who can approve (PRO-022).
        ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=self.creative)
        person = make_membership(self.agency, Role.CLIENT, username="cliente-padaria")
        ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=person)
        self.service = build_content_service()
        self.draft_id = self._create("Rascunho")
        self.client.force_login(self.owner.user)

    def _create(self, title):
        return self.service.create(
            actor_for(self.owner),
            client_id=self.client_record.pk,
            networks=["instagram"],
            assignee_ids=[self.owner.user_id],
            planned_for=PLANNED_FOR,
            title=title,
            content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Legenda"),
        )

    def _column(self, kind):
        return next(c for c in active_columns(self.agency.pk) if c.kind == kind.value)

    def _card_html(self, response, pk):
        return response.content.decode().split(f'data-content-id="{pk}"')[1].split("</a>")[0]

    def test_the_board_shows_one_column_per_board_column_in_order(self):
        response = self.client.get(reverse("content_board"))

        kinds = [column["kind"] for column in response.context["board_columns"]]
        self.assertEqual(len(kinds), 12)
        self.assertEqual(kinds[-1], ColumnKind.PUBLISHED.value)
        self.assertIn("Schedule", [column["label"] for column in response.context["board_columns"]])

    def test_the_owner_can_drop_a_card_into_client_approval_and_the_page_says_so(self):
        response = self.client.get(reverse("content_board"))

        approval = self._column(ColumnKind.CLIENT_APPROVAL)
        self.assertIn(str(approval.pk), self._card_html(response, self.draft_id))
        self.assertContains(response, 'id="move-dialog"')

    def test_a_creative_cannot_drop_into_client_approval_or_scheduled(self):
        self.client.force_login(self.creative.user)

        response = self.client.get(reverse("content_board"))

        card = self._card_html(response, self.draft_id)
        self.assertNotIn(str(self._column(ColumnKind.CLIENT_APPROVAL).pk), card)
        self.assertNotIn(str(self._column(ColumnKind.SCHEDULED).pk), card)
        # The card starts in Cronograma, so its own column is not a drop target; Gravação is.
        recording = next(c for c in active_columns(self.agency.pk) if c.standard_key == "gravacao")
        self.assertIn(str(recording.pk), card)

    def test_a_drop_moves_the_card_to_its_column_and_returns_to_the_board(self):
        response = self.client.post(
            reverse("content_move", args=[self.draft_id]),
            {"column": str(self._column(ColumnKind.ADJUSTMENT).pk), "reason": "Change the headline",
             "next": reverse("content_board")},
        )

        self.assertRedirects(response, reverse("content_board"))
        row = ContentItem.objects.get(pk=self.draft_id)
        self.assertEqual(row.state, ContentState.CHANGES_REQUESTED.value)
        self.assertEqual(row.column_id, self._column(ColumnKind.ADJUSTMENT).pk)

    def test_a_drop_without_the_reason_the_column_asks_for_changes_nothing(self):
        response = self.client.post(
            reverse("content_move", args=[self.draft_id]),
            {"column": str(self._column(ColumnKind.ADJUSTMENT).pk), "reason": "", "next": reverse("content_board")},
        )

        self.assertRedirects(response, reverse("content_board"))
        self.assertEqual(ContentItem.objects.get(pk=self.draft_id).state, ContentState.DRAFT.value)

    def test_a_drop_into_approval_leaves_the_card_in_the_approval_column_when_the_client_is_still_to_approve(self):
        self.client.post(
            reverse("content_move", args=[self.draft_id]),
            {"column": str(self._column(ColumnKind.CLIENT_APPROVAL).pk)},
        )

        row = ContentItem.objects.get(pk=self.draft_id)
        self.assertEqual(row.state, ContentState.CLIENT_REVIEW.value)
        self.assertEqual(row.column_id, self._column(ColumnKind.CLIENT_APPROVAL).pk)

    def test_an_unsafe_return_address_is_ignored(self):
        response = self.client.post(
            reverse("content_move", args=[self.draft_id]),
            {"column": str(self._column(ColumnKind.WORK).pk), "next": "https://evil.example.com/"},
        )

        self.assertRedirects(response, reverse("content_detail", args=[self.draft_id]))

    def test_a_get_on_the_move_endpoint_is_not_allowed(self):
        response = self.client.get(reverse("content_move", args=[self.draft_id]))

        self.assertEqual(response.status_code, 405)

    def test_an_organization_outsider_cannot_move_a_card_of_another_agency(self):
        other = make_owner(make_organization("Outra agência"))
        self.client.force_login(other.user)

        response = self.client.post(
            reverse("content_move", args=[self.draft_id]),
            {"column": str(self._column(ColumnKind.WORK).pk)},
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(ContentItem.objects.get(pk=self.draft_id).state, ContentState.DRAFT.value)

    def test_the_filter_panel_stays_folded_and_a_chip_removes_each_filter(self):
        """NAV-014, D-185: the results come first; the filters in use are links that take them off."""
        page = self.client.get(
            reverse("content_board"), {"client": self.client_record.pk, "month": "2026-12", "col_1_page": "2"}
        )

        self.assertContains(page, '<details class="filters card filter-bar">')
        self.assertContains(page, 'class="filter-chip" href="?month=2026-12"')  # without the client and the page number
        self.assertContains(page, f'class="filter-chip" href="?client={self.client_record.pk}"')

    def test_a_wrong_filter_opens_the_panel_with_the_reason(self):
        page = self.client.get(reverse("content_board"), {"month": "x"})

        self.assertContains(page, '<details class="filters card filter-bar" open>')
        self.assertContains(page, "Enter a month as YYYY-MM.")

    def test_a_fetch_moves_the_card_and_answers_without_a_page(self):
        """PRO-060, D-183: the board asks with fetch, so nothing reloads."""
        response = self.client.post(
            reverse("content_move", args=[self.draft_id]),
            {"column": str(self._column(ColumnKind.ADJUSTMENT).pk), "reason": "Change the headline"},
            headers={"X-Requested-With": "fetch"},
        )

        self.assertEqual(response.json(), {"ok": True, "message": "Card moved."})
        self.assertEqual(ContentItem.objects.get(pk=self.draft_id).state, ContentState.CHANGES_REQUESTED.value)
        # The result is in the answer, not left waiting for the next page.
        self.assertNotContains(self.client.get(reverse("content_board")), "message-success\">Card moved.")

    def test_a_refused_fetch_says_why_and_changes_nothing(self):
        response = self.client.post(
            reverse("content_move", args=[self.draft_id]),
            {"column": str(self._column(ColumnKind.ADJUSTMENT).pk), "reason": ""},
            headers={"X-Requested-With": "fetch"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["ok"])
        self.assertTrue(response.json()["message"])
        self.assertEqual(ContentItem.objects.get(pk=self.draft_id).state, ContentState.DRAFT.value)

    def test_board_and_list_switch_to_each_other_and_keep_the_shared_filters(self):
        """NAV-029, D-183: there is always a way back."""
        board = self.client.get(reverse("content_board"), {"client": self.client_record.pk, "month": "2026-12"})
        self.assertContains(board, f'href="{reverse("content_list")}?client={self.client_record.pk}"')

        listed = self.client.get(reverse("content_list"), {"network": "instagram", "state": "draft"})
        self.assertContains(listed, f'href="{reverse("content_board")}?network=instagram"')

    def test_cards_of_the_columns_are_listed_by_kind(self):
        response = self.client.get(reverse("content_board"))

        self.assertIn("Rascunho", titles_by_kind(response)[ColumnKind.WORK.value])
        self.assertEqual(board_items(response)[0].title, "Rascunho")

    def test_a_card_that_loses_its_column_shows_under_unset(self):
        ContentItem.objects.filter(pk=self.draft_id).update(column=None)

        response = self.client.get(reverse("content_board"))

        self.assertIn("Rascunho", [item.title for item in response.context["unset_items"]])

    def test_the_status_tab_offers_only_the_columns_this_person_may_use(self):
        url = reverse("content_edit", args=[self.draft_id]) + "?tab=status"

        owner_page = self.client.get(url)
        self.assertContains(owner_page, 'name="column" value="' + str(self._column(ColumnKind.CLIENT_APPROVAL).pk))

        self.client.force_login(self.creative.user)
        creative_page = self.client.get(url)
        self.assertNotContains(
            creative_page, 'name="column" value="' + str(self._column(ColumnKind.ADJUSTMENT).pk)
        )
        # A creative moves cards between work columns only (PRO-035): Gravação is offered, Ajuste is not.
        recording = next(c for c in active_columns(self.agency.pk) if c.standard_key == "gravacao")
        self.assertContains(creative_page, 'name="column" value="' + str(recording.pk))
        self.assertNotContains(creative_page, 'name="column" value="' + str(self._column(ColumnKind.ADJUSTMENT).pk))

    def test_a_move_is_kept_in_the_history_with_its_reason(self):
        self.client.post(
            reverse("content_move", args=[self.draft_id]),
            {"column": str(self._column(ColumnKind.ADJUSTMENT).pk), "reason": "Change the headline",
             "next": reverse("content_edit", args=[self.draft_id]) + "?tab=status"},
        )

        response = self.client.get(reverse("content_edit", args=[self.draft_id]) + "?tab=status")

        self.assertContains(response, "Card moved")
        self.assertContains(response, "Change the headline")
