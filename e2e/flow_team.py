"""What the team does with scripts, drags and forms (PRO-032, FIN, CLI-005, SCR-001; DLV-200)."""

import time

from django.urls import reverse
from playwright.sync_api import expect

from apps.clients.models import ClientNetworkHandle
from apps.finance.models import FinanceEntry
from apps.finance.services import ensure_default_categories
from apps.production.domain.states import ContentState
from apps.production.models import ContentItem

from .base import BrowserTestCase


class BoardFlow(BrowserTestCase):
    def column(self, page, kind, position=0):
        return page.locator(f".column[data-kind={kind}]").nth(position)

    def test_a_card_is_dragged_to_another_work_column(self):
        post = self.create_post()
        page = self.open_browser(self.owner)
        page.goto(reverse("content_board"))
        target = self.column(page, "work", 1)
        page.evaluate("() => { window.samePage = true; }")
        page.locator(f"[data-content-id='{post.pk}']").drag_to(target)

        # PRO-060: the card moves at once and the page is not loaded again; the message says the server kept it.
        expect(page.locator("#board-status")).to_have_text("Card moved.")
        self.assertTrue(page.evaluate("() => window.samePage === true"))
        moved = target.locator(f"[data-content-id='{post.pk}']")
        expect(moved).to_be_visible()
        self.assertEqual(str(ContentItem.objects.get(pk=post.pk).column_id), target.get_attribute("data-column-id"))

    def test_a_drop_that_needs_a_reason_asks_for_it_first(self):
        """PRO-036: Ajuste asks for the reason; Cancel changes nothing."""
        post = self.create_post(state=ContentState.CLIENT_REVIEW)
        page = self.open_browser(self.owner)
        page.goto(reverse("content_board"))
        card = page.locator(f"[data-content-id='{post.pk}']")
        card.drag_to(self.column(page, "adjustment"))
        dialog = page.locator("#move-dialog")
        expect(dialog).to_be_visible()
        dialog.locator("[data-move-cancel]").click()
        self.assertEqual(self.state_of(post), ContentState.CLIENT_REVIEW.value)

        card.drag_to(self.column(page, "adjustment"))
        page.fill("#move-reason", "Trocar a foto")
        dialog.locator("button:not([data-move-cancel])").click()

        expect(page.locator("#board-status")).to_have_text("Card moved.")
        expect(self.column(page, "adjustment").locator(f"[data-content-id='{post.pk}']")).to_be_visible()
        self.assertEqual(self.state_of(post), ContentState.CHANGES_REQUESTED.value)

    def test_publishing_on_two_accounts_asks_for_a_link_on_each(self):
        """PRO-062."""
        accounts = [
            ClientNetworkHandle.objects.create(
                organization=self.agency, client=self.bakery, network="instagram", handle=handle, enabled=True
            )
            for handle in ("padaria", "padaria.rio")
        ]
        post = self.create_post(state=ContentState.APPROVED)
        ContentItem.objects.filter(pk=post.pk).update(
            network_accounts={"instagram": [str(account.pk) for account in accounts]}
        )
        page = self.open_browser(self.owner)
        page.goto(reverse("content_board"))
        published = self.column(page, "published")
        # Started by hand: drag_to scrolls after the button goes down, and Chrome then starts no drag.
        page.locator(f"[data-content-id='{post.pk}']").hover()
        page.mouse.down()
        page.mouse.move(700, 500, steps=5)
        published.scroll_into_view_if_needed()
        published.hover()
        published.hover()
        page.mouse.up()
        expect(page.locator("#move-dialog")).to_be_visible()
        expect(page.locator("#move-link")).to_be_hidden()
        page.get_by_label("Instagram: @padaria", exact=True).fill("https://www.instagram.com/p/a/")
        page.get_by_label("Instagram: @padaria.rio").fill("https://www.instagram.com/p/b/")
        page.locator("#move-dialog .button-primary").click()

        expect(page.locator("#board-status")).to_have_text("Card moved.")
        self.assertEqual(self.state_of(post), ContentState.PUBLISHED.value)
        self.assertEqual(len(ContentItem.objects.get(pk=post.pk).published_links), 2)


class FormFlow(BrowserTestCase):
    def test_the_category_list_follows_the_type_and_a_double_tap_saves_once(self):
        """FIN-019, SCR-001 (D-176)."""
        ensure_default_categories(self.owner)
        page = self.open_browser(self.owner)

        def slow(route):
            if route.request.method == "POST":
                time.sleep(1)
            route.continue_()

        page.route("**/finance/entries/new/", slow)
        page.goto(reverse("finance_entry_create"))
        page.select_option("#id_entry_type", "expense")
        options = page.locator("#id_category option")
        expect(options.filter(has_text="Impostos")).to_have_count(1)
        expect(options.filter(has_text="Receita recorrente")).to_have_count(0)
        page.select_option("#id_category", label="Impostos")
        page.fill("#id_description", "DAS")
        page.fill("#id_amount", "120,00")
        page.fill("#id_due_date", "2030-01-20")
        page.get_by_role("button", name="Save entry").evaluate("button => { button.click(); button.click(); }")

        page.wait_for_url(lambda url: "/entries/new/" not in url)
        self.assertEqual(FinanceEntry.objects.filter(description="DAS").count(), 1)

    def test_archiving_a_client_asks_first(self):
        """CLI-005."""
        page = self.open_browser(self.owner)
        page.goto(reverse("client_edit_admin", args=[self.bakery.pk]))
        answers = iter([False, True])
        questions = []

        def answer(dialog):
            questions.append(dialog.message)
            if next(answers):
                dialog.accept()
            else:
                dialog.dismiss()

        page.on("dialog", answer)
        page.locator("[name=active]").evaluate("box => { box.checked = false; }")
        save = page.locator("form.client-form button:not([type=button])").last
        save.click()
        self.bakery.refresh_from_db()
        self.assertIsNone(self.bakery.archived_at)

        save.click()
        page.wait_for_url(f"**{reverse('client_detail', args=[self.bakery.pk])}")
        self.bakery.refresh_from_db()
        self.assertIsNotNone(self.bakery.archived_at)
        self.assertIn("Padaria", questions[0])


class NewPostFlow(BrowserTestCase):
    def test_a_client_with_two_accounts_asks_which_one_to_publish_on(self):
        """CLI-027, PRO-061: the only account of a network is chosen alone; with two, the person chooses."""
        for network, handle in (("instagram", "padaria"), ("instagram", "padaria.rio"), ("youtube", "padaria-tv")):
            ClientNetworkHandle.objects.create(
                organization=self.agency, client=self.bakery, network=network, handle=handle, enabled=True
            )
        page = self.open_browser(self.owner)
        page.goto(reverse("content_create"))
        page.select_option("main [name=client]", str(self.bakery.pk))
        for name in ("Instagram", "YouTube"):
            page.locator("[name=networks] + span", has_text=name).click()
        chosen = page.locator("[name=accounts]:checked")
        expect(chosen).to_have_count(1)

        page.fill("[name=title]", "Fornada")
        page.fill("[name=planned_for]", "2030-01-20T10:00")
        page.locator("[name=assignees] + span").first.click()
        for value in ("instagram:reels", "youtube:shorts"):
            page.locator(f"[name=formats][value='{value}'] + span").click()
        save = page.locator(".content-form button[type=submit]").last
        save.click()
        expect(page.locator(".errorlist")).to_contain_text("Instagram")

        page.locator("[name=accounts] + span", has_text="@padaria.rio").click()
        save.click()
        page.wait_for_url(lambda url: "/content/new/" not in url)
        post = ContentItem.objects.get(title="Fornada")
        self.assertIn("@padaria.rio", post.accounts_display)
        self.assertIn("@padaria-tv", post.accounts_display)
