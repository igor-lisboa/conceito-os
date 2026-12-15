"""Share and search metadata for every page (head tags in web/templates/base.html)."""

from django.conf import settings


def site_meta(request):
    """Expose the public site address and the indexing switch to templates."""
    return {
        "site_url": settings.SITE_URL,
        "site_indexable": settings.SITE_INDEXABLE,
    }
