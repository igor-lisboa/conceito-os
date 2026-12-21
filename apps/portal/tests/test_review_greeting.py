"""The review page greets the client with the agency's name (POR-013; never the platform's brand)."""

from django.urls import reverse

from apps.portal.tests.test_review_page import ReviewTestBase


class ReviewGreetingTests(ReviewTestBase):
    def test_the_signed_in_page_greets_with_the_agency_name(self):
        self.client.force_login(self.person.user)

        response = self.client.get(reverse("portal_list"))

        self.assertContains(response, "Hello! Here are the posts from Agência Sol for you to review.")
