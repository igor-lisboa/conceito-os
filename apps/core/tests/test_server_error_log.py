"""An unhandled server error is logged with its traceback and the person sees the branded 500 page (DLV-085, D-100).

D-100 decided logs only: no e-mail or other alert reaches a person yet, so this test checks the log record.
"""

from unittest import mock

from django.test import TestCase
from django.urls import reverse

from apps.core.testing import make_organization, make_owner


class ServerErrorLogTests(TestCase):
    def setUp(self):
        self.owner = make_owner(make_organization("Agência Erro"))

    def test_an_unhandled_error_is_logged_with_its_traceback_and_shows_the_500_page(self):
        self.client.force_login(self.owner.user)
        self.client.raise_request_exception = False

        with mock.patch("apps.core.views.HomeView.get", side_effect=RuntimeError("falha de teste")):
            with self.assertLogs("django.request", level="ERROR") as logs:
                response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 500)
        record = logs.records[0]
        self.assertIn("Internal Server Error", record.getMessage())
        self.assertIsNotNone(record.exc_info)
        self.assertIs(record.exc_info[0], RuntimeError)
        self.assertNotContains(response, "falha de teste", status_code=500)
