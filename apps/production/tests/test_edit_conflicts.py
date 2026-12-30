"""Two people editing one post: a save made from an older version is refused, and nothing is lost (PRO-011, D-122 2A).

The Information tab carries the version the person opened. A save made from an older version is refused: nothing is
saved, the typed text stays in the form, and the next save is refused too until the page is reloaded.
"""

from django.urls import reverse

from apps.production.models import ContentItem
from apps.production.tests.test_post_edit import PostEditBase


class EditConflictTests(PostEditBase):
    def url_edit(self):
        return reverse("content_edit", args=[self.piece_id])

    def test_the_form_carries_the_version_it_was_opened_on(self):
        page = self.client.get(self.url())

        self.assertEqual(page.context["information_form"].initial["base_version"], 1)
        self.assertContains(page, 'name="base_version"')

    def test_a_save_from_the_current_version_is_saved(self):
        response = self.client.post(self.url_edit(), self.information(title="Post novo", base_version=1))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.item().title, "Post novo")
        self.assertEqual(self.versions(), 2)

    # NFR-041
    def test_a_stale_save_is_refused_and_keeps_the_typed_text(self):
        # Ana and Bruno both open the post on version 1. Ana saves first.
        self.client.post(self.url_edit(), self.information(title="Da Ana", base_version=1))

        response = self.client.post(self.url_edit(), self.information(title="Do Bruno", base_version=1))

        self.assertEqual(response.status_code, 409)
        self.assertContains(response, "Do Bruno", status_code=409)  # the typed text is still on screen
        self.assertContains(response, "were not saved", status_code=409)
        self.assertEqual(ContentItem.objects.get(pk=self.piece_id).title, "Da Ana")
        self.assertEqual(self.versions(), 2)

    def test_the_next_save_stays_refused_until_the_page_is_reloaded(self):
        self.client.post(self.url_edit(), self.information(title="Da Ana", base_version=1))
        self.client.post(self.url_edit(), self.information(title="Do Bruno", base_version=1))

        again = self.client.post(self.url_edit(), self.information(title="Do Bruno", base_version=1))

        self.assertEqual(again.status_code, 409)
        self.assertEqual(self.item().title, "Da Ana")

    def test_a_reloaded_form_can_save_the_change_again(self):
        self.client.post(self.url_edit(), self.information(title="Da Ana", base_version=1))

        reloaded = self.client.get(self.url())
        base = reloaded.context["information_form"].initial["base_version"]
        response = self.client.post(self.url_edit(), self.information(title="Do Bruno", base_version=base))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.item().title, "Do Bruno")
        self.assertEqual(self.versions(), 3)

    def test_a_form_without_a_base_version_saves_as_before(self):
        response = self.client.post(self.url_edit(), self.information(title="Sem base"))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.item().title, "Sem base")
