"""Shared UI components (2026-12-28): the filter bar and the button (NAV-014; patterns in specs/ux/design-system.md)."""

from django.template.loader import render_to_string
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.core.testing import make_organization, make_owner


class ButtonComponentTests(SimpleTestCase):
    def test_a_button_with_an_address_is_a_link_in_the_chosen_variant(self):
        html = render_to_string("components/button.html", {"label": "Clear", "href": "/x/", "variant": "secondary"})
        self.assertIn('<a class="button button-secondary" href="/x/">Clear</a>', html)

    def test_a_small_submit_button_is_primary_by_default(self):
        html = render_to_string("components/button.html", {"label": "Filter", "small": True})
        self.assertIn('<button type="submit" class="button-primary button-small">Filter</button>', html)


class FilterBarComponentTests(TestCase):
    def setUp(self):
        self.agency = make_organization()
        self.owner = make_owner(self.agency)
        self.client.force_login(self.owner.user)

    # DSG-020
    def test_the_filter_bar_is_collapsed_on_a_list_with_no_filter_set(self):
        # NAV-014: closed by default.
        response = self.client.get(reverse("content_list"))
        self.assertContains(response, '<details class="filters card filter-bar">')

    def test_the_audit_filter_is_open_from_the_start_because_it_is_filter_first(self):
        # AUTH-020 (D-157): nothing listed on arrival, so the form is open.
        response = self.client.get(reverse("audit_log"))
        self.assertContains(response, '<details class="filters card filter-bar" open>')

    def test_a_hidden_field_stays_in_the_form_without_a_label(self):
        # The month key in the boosts list is hidden: it must reach the URL with no label or help text around it.
        from django import forms

        class Form(forms.Form):
            month = forms.CharField(widget=forms.HiddenInput, required=False)
            theme = forms.CharField(required=False)

        html = render_to_string(
            "components/filter_bar.html",
            {"fields": Form(initial={"month": "2026-12"}), "active": False, "clear_url": "/x/"},
        )
        self.assertIn('type="hidden" name="month" value="2026-12"', html)
        self.assertNotIn('for="id_month"', html)
        self.assertIn('for="id_theme"', html)
