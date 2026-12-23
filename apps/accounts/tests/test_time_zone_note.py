"""The viewer's time zone is named next to times only when it differs from the company's (AUTH-046, D-89).

The note is set by a context processor and shown on the dashboard, board card and post page next to a time.
These tests check the value; the note is rendered only where a time is shown. Storage is UTC.
"""

from django.test import TestCase
from django.urls import reverse

from apps.core.testing import make_organization, make_owner

PASSWORD = "senha-de-teste-123"


class TimeZoneNoteTests(TestCase):
    def setUp(self):
        self.organization = make_organization("Agência Fuso")
        self.organization.timezone = "America/Sao_Paulo"
        self.organization.save(update_fields=["timezone"])
        self.owner = make_owner(self.organization)
        self.owner.user.set_password(PASSWORD)
        self.owner.user.save()
        self.client.force_login(self.owner.user)

    def set_own_zone(self, zone):
        self.owner.user.timezone = zone
        self.owner.user.save(update_fields=["timezone"])

    def test_no_note_when_the_viewer_uses_the_company_zone(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.context["viewer_zone_note"], "")

    def test_no_note_when_the_viewers_own_zone_is_the_same_as_the_company_zone(self):
        self.set_own_zone("America/Sao_Paulo")

        response = self.client.get(reverse("home"))

        self.assertEqual(response.context["viewer_zone_note"], "")

    def test_the_zone_is_named_when_the_viewer_has_another_zone(self):
        self.set_own_zone("Europe/Lisbon")

        response = self.client.get(reverse("home"))

        self.assertEqual(response.context["viewer_zone_note"], "Europe/Lisbon")
