"""The post form offers only the formats every selected network allows (PRO-056; DLV-221).

The form carries the allowed formats of each network on each format radio, and the page script hides the rest.
The server still refuses a format a network does not allow: that is tested in test_network_formats.py.
"""

import json
from pathlib import Path

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.core.testing import make_organization, make_owner
from apps.production.domain.content import ALLOWED_FORMATS, Network
from apps.production.forms import ContentForm, format_widget_attrs

APP_JS = Path(__file__).resolve().parents[3] / "web" / "static" / "js" / "app.js"


class FormatMapTests(SimpleTestCase):
    def test_each_format_radio_carries_the_formats_of_every_network(self):
        attrs = format_widget_attrs()
        allowed = json.loads(attrs["data-formats-by-network"])

        self.assertEqual(set(allowed), {network.value for network in Network})
        self.assertEqual(
            sorted(allowed["youtube"]),
            sorted(item.value for item in ALLOWED_FORMATS[Network.YOUTUBE]),
        )

    def test_the_content_form_format_radios_have_the_map(self):
        widget = ContentForm.base_fields["content_format"].widget

        self.assertIn("data-formats-by-network", widget.attrs)

    def test_the_script_hides_formats_outside_the_chosen_networks(self):
        script = APP_JS.read_text(encoding="utf-8")

        self.assertIn('input[name="content_format"][data-formats-by-network]', script)
        self.assertIn("row.hidden = !shown", script)
        self.assertIn("[data-no-common-format]", script)


class FormatNarrowingPageTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client.force_login(self.owner.user)

    def test_the_new_post_page_renders_the_map_and_the_empty_common_format_note(self):
        response = self.client.get(reverse("content_create"))

        self.assertContains(response, "data-formats-by-network")
        self.assertContains(response, "No format is allowed on every network you chose.")
