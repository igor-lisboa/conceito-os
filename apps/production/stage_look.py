"""How the stage of a post looks, in one place: board, calendar, dashboard counters, badges and legend (DSG-016)."""

from .domain.states import ContentState

# Stage of a post (CAL-012): one emoji and one colour per stage, so the grid reads at a glance.
# The full label is still in the entry for screen readers and in the legend. Colours are
# set in web/static/css/app.css (.status-<key>).
CONTENT_STATUS_ICONS = {
    # Work columns share one colour (D-84, answer 3A, DSG-016); the icon and label tell them apart.
    ContentState.DRAFT: ("📝", "production"),
    ContentState.PLANNED: ("🗓️", "production"),
    ContentState.IN_PRODUCTION: ("🛠️", "production"),
    ContentState.INTERNAL_REVIEW: ("👀", "production"),
    ContentState.CLIENT_REVIEW: ("⏳", "client"),
    ContentState.CHANGES_REQUESTED: ("↩️", "changes"),
    ContentState.APPROVED: ("✅", "approved"),
    ContentState.SCHEDULED: ("🕒", "scheduled"),
    ContentState.PUBLISHED: ("🚀", "published"),
    ContentState.FAILED: ("⚠️", "failed"),
}


def stage_class(state):
    """The CSS class with the colour of a stage. An unknown value has no colour of its own."""
    try:
        return f"status-{CONTENT_STATUS_ICONS[ContentState(state)][1]}"
    except ValueError:
        return ""
