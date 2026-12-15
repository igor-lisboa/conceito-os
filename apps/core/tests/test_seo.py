"""Share metadata: icon, Open Graph and Twitter tags, canonical URL, and search indexing switch."""

from django.test import TestCase, override_settings
from django.urls import reverse


@override_settings(SITE_URL="https://site.example", SITE_INDEXABLE=False)
class ShareMetadataTests(TestCase):
    def setUp(self):
        self.response = self.client.get(reverse("landing"))
        self.html = self.response.content.decode()

    def test_icons_are_linked(self):
        self.assertIn('rel="icon" href="/static/img/icon.svg" type="image/svg+xml"', self.html)
        self.assertIn('rel="apple-touch-icon" href="/static/img/icon-512.png"', self.html)

    def test_open_graph_tags_use_the_public_address(self):
        self.assertIn('<meta property="og:title" content="MídiaOS">', self.html)
        self.assertIn('<meta property="og:site_name" content="MídiaOS">', self.html)
        self.assertIn('<meta property="og:image" content="https://site.example/static/img/share-card.png">', self.html)
        self.assertIn('<meta property="og:image:width" content="1200">', self.html)
        self.assertIn('<meta property="og:image:height" content="630">', self.html)

    def test_canonical_and_og_url_use_the_public_address(self):
        expected = f'https://site.example{reverse("landing")}'
        self.assertIn(f'<link rel="canonical" href="{expected}">', self.html)
        self.assertIn(f'<meta property="og:url" content="{expected}">', self.html)

    def test_twitter_card_is_large_image(self):
        self.assertIn('<meta name="twitter:card" content="summary_large_image">', self.html)

    def test_description_is_shared_by_meta_and_og(self):
        self.assertIn('<meta name="description" content="From the first idea', self.html)
        self.assertIn('<meta property="og:description" content="From the first idea', self.html)

    def test_site_is_hidden_from_search_engines_by_default(self):
        self.assertIn('<meta name="robots" content="noindex, nofollow">', self.html)


@override_settings(SITE_URL="https://site.example", SITE_INDEXABLE=True)
class IndexableSiteTests(TestCase):
    def test_no_noindex_tag_once_the_site_is_open(self):
        html = self.client.get(reverse("landing")).content.decode()
        self.assertNotIn('name="robots"', html)
