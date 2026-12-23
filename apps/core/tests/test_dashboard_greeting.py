"""The dashboard greeting and date (SCR-040, D-65, MVP acceptance: dashboard row).

The greeting uses the first name (or the username when there is none) and the date uses the person's
current language. The date is written with the same format string the template uses.
"""

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from django.utils.dateformat import format as date_format

from apps.core.testing import make_organization, make_owner

PASSWORD = "senha-de-teste-123"


class DashboardGreetingTests(TestCase):
    def setUp(self):
        self.organization = make_organization("Agência Saudação")
        self.owner = make_owner(self.organization)
        self.owner.user.first_name = "Dona"
        self.owner.user.set_password(PASSWORD)
        self.owner.user.save()
        self.client.force_login(self.owner.user)

    def test_the_greeting_uses_the_first_name(self):
        response = self.client.get(reverse("home"))

        self.assertContains(response, "Hello, Dona")

    def test_the_greeting_falls_back_to_the_username_without_a_first_name(self):
        self.owner.user.first_name = ""
        self.owner.user.save()

        response = self.client.get(reverse("home"))

        self.assertContains(response, f"Hello, {self.owner.user.username}")

    def test_today_is_shown_under_the_greeting(self):
        response = self.client.get(reverse("home"))

        expected = date_format(timezone.localdate(), "l, j F Y")
        self.assertContains(response, expected)
