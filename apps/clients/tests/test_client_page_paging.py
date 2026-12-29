"""The client page pages its long lists (Igor, 2026-12-28): content, library, people who approve and the links.

Each list has its own page parameter, so paging one list keeps the others where they are. A big client must reach
every item: nothing is cut to the first rows without a next page.
"""

from datetime import timedelta

from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import Role
from apps.clients.models import AssetKind, BrandAsset, Client, ClientAccess
from apps.core.pagination import PAGE_SIZE, paged
from apps.core.testing import make_membership, make_organization, make_owner
from apps.production.models import ContentItem


class ClientPagingTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client_record = Client.objects.create(organization=self.agency, name="Padaria Grande")
        for number in range(PAGE_SIZE + 2):
            post = ContentItem.objects.create(
                organization=self.agency, client=self.client_record, title=f"Post {number:02d}",
                content_format="static",
            )
            # One minute apart: rows made in the same clock tick have no order.
            ContentItem.objects.filter(pk=post.pk).update(
                updated_at=timezone.now() - timedelta(minutes=PAGE_SIZE + 2 - number)
            )
            BrandAsset.objects.create(
                organization=self.agency, client=self.client_record, title=f"Link {number:02d}",
                kind=AssetKind.OTHER.value, url="https://example.com/asset",
            )
        self.client.force_login(self.owner.user)
        self.url = reverse("client_detail", args=[self.client_record.pk])

    def test_content_is_split_over_pages_and_the_rest_is_reachable(self):
        first = self.client.get(self.url)
        second = self.client.get(self.url, {"content_page": 2})

        page = first.context["content_page"]
        self.assertEqual(page.paginator.count, PAGE_SIZE + 2)
        self.assertEqual(len(page.object_list), PAGE_SIZE)
        self.assertEqual(len(second.context["content_page"].object_list), 2)
        # Newest first: the second page holds the two oldest pieces.
        self.assertContains(second, "Post 00")
        self.assertNotContains(first, "Post 00")

    def test_paging_one_list_keeps_the_others_on_their_first_page(self):
        response = self.client.get(self.url, {"library_page": 2})

        self.assertEqual(response.context["library_page"].number, 2)
        self.assertEqual(response.context["content_page"].number, 1)

    def test_the_next_page_link_keeps_the_other_parameters(self):
        response = self.client.get(self.url, {"content_page": 1, "library_page": 1})

        href = response.context["content_page"].next_href
        self.assertIn("content_page=2", href)
        self.assertIn("library_page=1", href)

    def test_a_bad_page_number_gives_a_real_page(self):
        response = self.client.get(self.url, {"content_page": "abc"})

        self.assertEqual(response.context["content_page"].number, 1)

    def test_a_page_beyond_the_end_gives_the_last_page(self):
        response = self.client.get(self.url, {"library_page": 999})

        self.assertEqual(response.context["library_page"].number, 2)

    def test_people_who_approve_are_paged(self):
        for number in range(PAGE_SIZE + 1):
            member = make_membership(self.agency, Role.CLIENT, username=f"contato{number}")
            ClientAccess.objects.create(organization=self.agency, client=self.client_record, membership=member)

        response = self.client.get(self.url)

        self.assertEqual(response.context["contacts_page"].paginator.count, PAGE_SIZE + 1)
        self.assertEqual(len(response.context["contacts_page"].object_list), PAGE_SIZE)

    def test_the_helper_gives_no_next_link_on_the_last_page(self):
        request = RequestFactory().get("/", {"x": "1"})
        page = paged(request, list(range(3)), "p", per_page=10)

        self.assertEqual(page.prev_href, "")
        self.assertEqual(page.next_href, "")
