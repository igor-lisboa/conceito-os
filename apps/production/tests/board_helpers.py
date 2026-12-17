"""Reading the production board page in tests (DLV-034): cards per board column, then Unset."""


def board_items(response):
    """Every card on the board, in column order, then the Unset cards."""
    cards = [item for column in response.context["board_columns"] for item in column["items"]]
    return cards + list(response.context["unset_items"])


def titles_by_kind(response):
    """The card titles per column kind (work, client_approval, ...), so tests do not depend on column names."""
    titles = {}
    for column in response.context["board_columns"]:
        titles.setdefault(column["kind"], []).extend(item.title for item in column["items"])
    return titles
