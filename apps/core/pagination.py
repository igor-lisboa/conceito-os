"""Paging for long lists on a page (Igor, 2026-12-28: big clients must see all their information).

Each list has its own page parameter, so paging one list keeps the others where they are. The querystring of the
current request is kept, so filters survive a page change. Lists are paged in the database; a list is never cut to
its first rows without a way to reach the rest.
"""

from django.core.paginator import Paginator

PAGE_SIZE = 10  # sub-lists on a record page
LIST_PAGE_SIZE = 20  # a list page of a whole section


def paged(request, items, param, per_page=PAGE_SIZE):
    """The page of `items` named by request.GET[param] (a bad number gives the first or last page).

    The returned page also carries `param`, `prev_href` and `next_href` (empty when there is none), for the
    pagination component.
    """
    page = Paginator(items, per_page).get_page(request.GET.get(param, 1))
    query = request.GET.copy()

    def href(number):
        query[param] = number
        return f"?{query.urlencode()}"

    page.param = param
    page.prev_href = href(page.previous_page_number()) if page.has_previous() else ""
    page.next_href = href(page.next_page_number()) if page.has_next() else ""
    return page
