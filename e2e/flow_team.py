"""What the team does with scripts, drags and forms (PRO-032, FIN, CLI-005, SCR-001; DLV-200)."""

import time

from django.urls import reverse
from playwright.sync_api import expect

from apps.clients.models import ClientNetworkHandle
from apps.crm.models import Lead
from apps.finance.models import FinanceEntry
from apps.finance.services import ensure_default_categories
from apps.production.domain.states import ContentState
from apps.production.models import ContentItem

from .base import PHONE, BrowserTestCase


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
        save = page.locator("[data-steps-final]")
        save.click()
        expect(page.locator(".errorlist")).to_contain_text("Instagram")

        page.locator("[name=accounts] + span", has_text="@padaria.rio").click()
        save.click()
        page.wait_for_url(lambda url: "/content/new/" not in url)
        post = ContentItem.objects.get(title="Fornada")
        self.assertIn("@padaria.rio", post.accounts_display)
        self.assertIn("@padaria-tv", post.accounts_display)

    def test_on_a_phone_the_form_comes_in_steps_and_ends_in_a_review(self):
        """PRO-063: text, media, date and networks, review. A wrong step does not open the next one."""
        page = self.open_browser(self.owner, PHONE)
        page.goto(reverse("content_create"))
        step, following = page.locator("[data-steps-title]"), page.locator("[data-steps-next]")
        expect(step).to_have_text("Text")
        expect(page.locator("[name=planned_for]")).to_be_hidden()
        page.select_option("main [name=client]", str(self.bakery.pk))
        following.click()
        expect(step).to_have_text("Text")  # the title is required

        page.fill("[name=title]", "Fornada")
        page.press("[name=title]", "Enter")
        expect(step).to_have_text("Media")
        following.click()
        expect(step).to_have_text("Date and networks")
        page.fill("[name=planned_for]", "2030-01-20T10:00")
        page.locator("[name=networks] + span", has_text="Instagram").click()
        page.locator("[name=formats][value='instagram:reels'] + span").click()
        page.locator("[name=assignees] + span").first.click()
        following.click()

        review = page.locator("[data-steps-review]")
        for text in ("Padaria", "Fornada", "Instagram: Reels", "Not filled in"):
            expect(review).to_contain_text(text)
        page.locator("[data-steps-back]").click()
        expect(page.locator("[name=planned_for]")).to_have_value("2030-01-20T10:00")
        following.click()
        page.locator("[name=send_to_review]").click()
        page.wait_for_url(lambda url: "/content/new/" not in url)
        self.assertEqual(ContentItem.objects.get(title="Fornada").state, "internal_review")

    def test_a_chosen_network_without_a_format_stops_the_save(self):
        """PRO-047, D-222: the browser names it inside the network, before anything is sent."""
        page = self.open_browser(self.owner)
        page.goto(reverse("content_create"))
        page.select_option("main [name=client]", str(self.bakery.pk))
        page.fill("[name=title]", "Fornada")
        page.fill("[name=planned_for]", "2030-01-20T10:00")
        page.locator("[name=assignees] + span").first.click()
        for name in ("Instagram", "Facebook"):
            page.locator("[name=networks] + span", has_text=name).click()
        page.locator("[name=formats][value='instagram:reels'] + span").click()
        page.evaluate("() => { window.samePage = true; }")
        missing = page.locator("[data-network=facebook] [data-format-missing]")
        expect(missing).to_be_hidden()

        page.locator("[data-steps-final]").click()
        expect(missing).to_be_visible()
        expect(page.locator("[data-network=instagram] [data-format-missing]")).to_be_hidden()
        self.assertTrue(page.evaluate("() => window.samePage === true"))
        self.assertFalse(ContentItem.objects.exists())

        page.locator("[name=networks] + span", has_text="Facebook").click()  # without that network, it saves
        page.locator("[data-steps-final]").click()
        page.wait_for_url(lambda url: "/content/new/" not in url)
        post = ContentItem.objects.get()

        page.goto(reverse("content_edit", args=[post.pk]))  # the edit page follows the same rule
        page.locator("[name=formats][value='instagram:reels'] + span").click()
        page.locator("main .form-actions .button-primary").click()
        expect(page.locator("[data-network=instagram] [data-format-missing]")).to_be_visible()
        post.refresh_from_db()
        self.assertEqual(post.formats_by_network, {"instagram": ["reels"]})

    def test_on_a_phone_a_network_without_a_format_does_not_open_the_next_step(self):
        """PRO-063, D-222."""
        page = self.open_browser(self.owner, PHONE)
        page.goto(reverse("content_create"))
        page.select_option("main [name=client]", str(self.bakery.pk))
        page.fill("[name=title]", "Fornada")
        following = page.locator("[data-steps-next]")
        for _step in range(2):
            following.click()
        page.fill("[name=planned_for]", "2030-01-20T10:00")
        page.locator("[name=networks] + span", has_text="Instagram").click()
        following.click()
        expect(page.locator("[data-steps-title]")).to_have_text("Date and networks")
        expect(page.locator("[data-network=instagram] [data-format-missing]")).to_be_visible()

        page.locator("[name=formats][value='instagram:reels'] + span").click()
        expect(page.locator("[data-network=instagram] [data-format-missing]")).to_be_hidden()
        following.click()
        expect(page.locator("[data-steps-review]")).to_be_visible()

    def test_on_a_phone_the_server_error_opens_its_own_step(self):
        page = self.open_browser(self.owner, PHONE)
        page.goto(reverse("content_create"))
        page.select_option("main [name=client]", str(self.bakery.pk))
        page.fill("[name=title]", "Fornada")
        for _step in range(2):
            page.locator("[data-steps-next]").click()
        page.fill("[name=planned_for]", "2030-01-20T10:00")
        page.locator("[data-steps-next]").click()
        page.locator("[data-steps-final]").click()  # no network was chosen: only the server checks it
        expect(page.locator("[data-steps-title]")).to_have_text("Date and networks")
        expect(page.locator(".errorlist").first).to_be_visible()

    def test_on_a_computer_the_whole_form_is_on_the_page(self):
        page = self.open_browser(self.owner)
        page.goto(reverse("content_create"))
        for name in ("title", "caption", "media_url", "planned_for"):
            expect(page.locator(f"[name={name}]")).to_be_visible()
        expect(page.locator("[data-steps-next]")).to_be_hidden()
        expect(page.locator("[name=send_to_review]")).to_be_hidden()


class LeadBoardFlow(BrowserTestCase):
    def test_a_lead_declines_only_with_a_reason(self):
        """CRM-010: the drag and the Move menu ask why. Cancel puts the card back."""
        lead = Lead.objects.create(organization=self.agency, name="Clínica Sorriso", owner=self.owner, stage="hot")
        page = self.open_browser(self.owner)
        page.goto(reverse("lead_board"))
        declined = page.locator(".lead-column[data-stage=declined]")
        card = page.locator(f"[data-lead-id='{lead.pk}']")
        declined.scroll_into_view_if_needed()  # the board scrolls: Hot and Declined are visible together
        card.drag_to(declined)
        dialog = page.locator("#decline-dialog")
        expect(dialog).to_be_visible()
        dialog.get_by_role("button", name="Cancel").click()
        expect(page.locator(".lead-column[data-stage=hot]").locator(".lead-card")).to_have_count(1)
        self.assertEqual(Lead.objects.get().stage, "hot")

        card.locator("summary").click()
        card.locator("select").select_option("declined")
        card.locator(".lead-stage-form button").click()
        page.fill("#decline-reason", "Sem verba este ano")
        dialog.get_by_role("button", name="Move to Declined").click()

        expect(page.locator("#board-status")).to_have_text("Lead moved.")
        moved = Lead.objects.get()
        self.assertEqual((moved.stage, moved.decline_reason), ("declined", "Sem verba este ano"))
