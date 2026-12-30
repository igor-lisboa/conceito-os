"""A post from its creation to the client's approval, signed in and through the link (PRO, POR; DLV-200)."""

from django.urls import reverse
from playwright.sync_api import expect

from apps.portal import links
from apps.production.domain.states import ContentState
from apps.production.models import Approval, ApprovalView, ContentItem

from .base import PHONE, BrowserTestCase


class ApprovalFlow(BrowserTestCase):
    def accept_questions(self, page):
        page.on("dialog", lambda dialog: dialog.accept())

    # POR-007
    def test_from_a_new_post_to_the_clients_approval(self):
        """PRO-046 to PRO-049, PRO-010, POR-013, PRO-044."""
        team = self.open_browser(self.owner)
        team.goto(reverse("content_create"))
        team.get_by_label("Client", exact=False).first.select_option(label="Padaria")
        team.fill("#id_title", "Sonho de creme")
        team.fill("#id_planned_for", "2030-03-10T09:00")
        team.locator("label.form-chip", has=team.locator("input[name=networks][value=instagram]")).click()
        formats = team.locator("[data-network=instagram]")
        expect(formats).to_be_visible()
        expect(team.locator("[data-network=tiktok]")).to_be_hidden()  # only the chosen network's formats show
        formats.locator("label.form-chip").first.click()
        team.locator(f"label.form-chip:has(input[name=assignees][value='{self.owner.user_id}'])").click()
        team.fill("#id_caption", "Só hoje")
        team.get_by_role("button", name="Create content").click()

        team.get_by_role("link", name="Sonho de creme").click()  # saving returns to the list
        expect(team.get_by_role("heading", name="Sonho de creme")).to_be_visible()
        for step in ("Plan", "Start production", "Send to internal review", "Approve internally"):
            team.get_by_role("button", name=step, exact=True).click()
        expect(team.locator(".state-badge.status-client").first).to_be_visible()
        team_page = team.url

        client = self.open_browser(self.approver, PHONE)
        self.accept_questions(client)
        client.goto(reverse("portal_list"))
        expect(client.get_by_text("1 post is waiting for you.")).to_be_visible()
        client.get_by_role("button", name="Approve", exact=True).click()
        expect(client.get_by_text("Your decision was recorded")).to_be_visible()

        team.goto(team_page)
        expect(team.locator(".state-badge.status-approved").first).to_be_visible()
        self.assertEqual(ContentItem.objects.get().state, ContentState.APPROVED.value)

    def test_a_visitor_asks_for_an_adjustment_then_approves_through_the_link(self):
        """POR-014 to POR-016: the message is required, and the browser remembers the typed name."""
        post = self.create_post(state=ContentState.CLIENT_REVIEW)
        other = self.create_post("Bolo de fubá", state=ContentState.CLIENT_REVIEW)
        address = reverse("approval_link_page", args=[links.create_link(self.owner, self.bakery).token])
        visitor = self.open_browser(size=PHONE)
        self.accept_questions(visitor)
        visitor.goto(address)

        card = visitor.locator(f"#post-{post.pk}")
        card.get_by_label("Your name").first.fill("Maria")
        card.get_by_role("button", name="Request adjustment").click()
        expect(visitor.get_by_role("alert").first).to_be_visible()  # no message typed
        self.assertEqual(self.state_of(post), ContentState.CLIENT_REVIEW.value)

        card.get_by_label("Message", exact=False).first.fill("Trocar a foto")
        card.get_by_role("button", name="Request adjustment").click()
        expect(visitor.get_by_text("Your decision was recorded")).to_be_visible()
        self.assertEqual(self.state_of(post), ContentState.CHANGES_REQUESTED.value)

        card = visitor.locator(f"#post-{other.pk}")
        expect(card.get_by_label("Your name").first).to_have_value("Maria")
        card.get_by_role("button", name="Approve", exact=True).click()
        expect(visitor.get_by_text("Your decision was recorded")).to_be_visible()
        self.assertEqual(self.state_of(other), ContentState.APPROVED.value)
        self.assertEqual(
            Approval.objects.filter(content=other, approval_link__isnull=False).get().typed_name, "Maria"
        )

    def test_a_no_to_the_question_sends_nothing(self):
        """UXC-30, D-126."""
        post = self.create_post(state=ContentState.CLIENT_REVIEW)
        client = self.open_browser(self.approver, PHONE)
        client.on("dialog", lambda dialog: dialog.dismiss())
        client.goto(reverse("portal_list"))
        client.get_by_role("button", name="Approve", exact=True).click()

        self.assertEqual(client.locator("form[aria-busy]").count(), 0)
        self.assertEqual(self.state_of(post), ContentState.CLIENT_REVIEW.value)

    def test_only_a_post_that_stayed_on_the_screen_was_seen(self):
        """POR-027, D-177."""
        posts = [self.create_post(f"Post {n}", state=ContentState.CLIENT_REVIEW) for n in range(3)]
        client = self.open_browser(self.approver, PHONE)
        with client.expect_response("**/seen/") as sent:
            client.goto(reverse("portal_list"))
        self.assertEqual(sent.value.status, 204)
        self.assertEqual(ApprovalView.objects.count(), 1)

        for post in posts:
            card = client.locator(f"#post-{post.pk}")
            card.scroll_into_view_if_needed()
            client.wait_for_timeout(1_800)
        client.wait_for_timeout(1_200)
        self.assertEqual(ApprovalView.objects.values("content").distinct().count(), 3)
