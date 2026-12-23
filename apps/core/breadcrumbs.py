"""Breadcrumbs on desktop deep pages (SCR-001, NAV-*): a trail from the section down to the current page.

A view puts `breadcrumbs` in its context. The last crumb is the current page, so it has no link.
Each link opens the page it names (UXC-27); the template shows the trail from 1024 px up only.
"""


def crumbs(*items):
    """Build the trail from (label, url) pairs. Pass None as the url for the current page."""
    return [{"label": label, "url": url} for label, url in items]
