"""The design tokens, read from the stylesheet, and their contrast (DSG-001, DSG-003, DSG-006).

The stylesheet is the only place where a token has a value. The design guide page and the tests read it from there, so
neither can say something the product does not do.
"""

import re
from functools import cache
from pathlib import Path

from django.conf import settings

STYLESHEET = Path(settings.BASE_DIR) / "web" / "static" / "css" / "app.css"
LIGHT, DARK = ":root {", ':root[data-theme="dark"]'

TEXT_MINIMUM = 4.5  # WCAG AA for text
SHAPE_MINIMUM = 3  # WCAG AA for borders, icons and colour marks

# The text the stylesheet puts on each surface.
TEXT_PAIRS = [
    ("text", "background"),
    ("text", "surface"),
    ("text", "primary"),
    ("text", "accent"),
    ("text", "neutral"),
    ("link", "background"),
    ("link", "surface"),
    ("danger", "background"),
    ("danger", "surface"),
    ("muted", "background"),
    ("muted", "surface"),
    ("muted", "soft"),
    ("link", "soft"),
    ("on-strong", "strong"),
]


def _channel(value):
    value = value / 255
    return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4


def luminance(hex_colour):
    hex_colour = hex_colour.lstrip("#")
    r, g, b = (int(hex_colour[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast(a, b):
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


@cache
def stylesheet():
    """The stylesheet without its comments. It changes only with a deploy."""
    return re.sub(r"/\*.*?\*/", "", STYLESHEET.read_text(encoding="utf-8"), flags=re.S)


def tokens(theme=LIGHT):
    """{"color-text": "#0e2f36"}: every token of a theme, in the order of the stylesheet."""
    blocks = re.findall(r"(?<![\w)])" + re.escape(theme) + r"[^{}]*?\{?([^{}]*)\}", stylesheet())
    return dict(re.findall(r"--([\w-]+):\s*([^;]+);", "".join(blocks)))


def colours(theme=LIGHT):
    return {name.removeprefix("color-"): value for name, value in tokens(theme).items() if name.startswith("color-")}
