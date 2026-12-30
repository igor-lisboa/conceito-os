"""What is written in a strategy and in an identity version (STR-003, BRD-001 to BRD-007)."""

import re

from django.utils.translation import gettext_lazy as _

from apps.core.exceptions import DomainError

from .models import IdentityVersion, StrategyVersion
from .research import clean_link
from .versions import Document

TEXT_MAX_LENGTH = 5000
MAX_PILLARS = 10
MAX_DIRECTIONS = 3


def _text(given, key):
    text = str(given.get(key) or "").strip()
    if len(text) > TEXT_MAX_LENGTH:
        raise DomainError("One of the texts is too long: 5000 characters at most.")
    return text


def _texts(given, fields):
    return {key: text for key, _label in fields if (text := _text(given, key))}


# --- strategy --------------------------------------------------------------------------------------------------------

STRATEGY_FIELDS = (
    ("goals", _("Goals")),
    ("kpis", _("How we will measure (KPIs)")),
    ("value_proposition", _("Value proposition")),
    ("positioning", _("Positioning")),
    ("audience", _("Audience")),
    ("instagram", _("Strategy for Instagram")),
    ("tiktok", _("Strategy for TikTok")),
    ("other_networks", _("Strategy for the other networks")),
    ("limits", _("Limits: what the brand does not do")),
)


def clean_pillars(text):
    """One pillar per line, as "Name: description". The description is optional."""
    pillars = []
    for line in str(text or "").splitlines():
        name, _colon, description = line.partition(":")
        name, description = name.strip(), description.strip()
        if not name:
            continue
        if len(name) > 60 or len(description) > 500:
            raise DomainError("A pillar has a name of up to 60 characters and a description of up to 500.")
        if name.casefold() in {pillar["name"].casefold() for pillar in pillars}:
            raise DomainError("Two pillars have the same name.")
        pillars.append({"name": name, "description": description})
    if len(pillars) > MAX_PILLARS:
        raise DomainError("A strategy has 10 pillars at most.")
    return pillars


def pillars_as_text(pillars):
    return "\n".join(f"{row['name']}: {row['description']}" if row["description"] else row["name"] for row in pillars)


def _clean_strategy(given):
    return {**_texts(given, STRATEGY_FIELDS), "pillars": clean_pillars(given.get("pillars"))}


def _check_strategy(content):
    if not (content.get("goals") and content.get("value_proposition") and content.get("pillars")):
        raise DomainError("Write the goals, the value proposition and at least one pillar before you send it.")
    if not any(content.get(network) for network in ("instagram", "tiktok", "other_networks")):
        raise DomainError("Write the strategy of at least one network before you send it.")


STRATEGY = Document("strategy", StrategyVersion, _clean_strategy, _check_strategy, "client_strategy")

# --- identity --------------------------------------------------------------------------------------------------------

IDENTITY_BRIEFING = (
    ("keep", _("What the client wants to keep")),
    ("change", _("What the client asked to change")),
    ("avoid", _("What to avoid")),
    ("references", _("References the client likes")),
    ("limits", _("Limits: budget, deadlines, rights")),
)
# BRD-002, in its order.
AUDIT_POINTS = (
    ("bio", _("Bio")),
    ("picture", _("Profile picture")),
    ("highlights", _("Highlights")),
    ("covers", _("Covers")),
    ("feed", _("Feed")),
    ("coherence", _("Visual coherence")),
    ("hierarchy", _("Hierarchy")),
    ("legibility", _("Legibility")),
    ("accessibility", _("Accessibility")),
    ("formats", _("Fit of each format")),
    ("networks", _("Same brand on Instagram and TikTok")),
)
VERDICTS = (("", _("Not checked")), ("good", _("Works well")), ("problem", _("Has a problem")))
IDENTITY_DIAGNOSIS = (
    ("strengths", _("Strengths")),
    ("problems", _("Problems observed")),
    ("hypotheses", _("Hypotheses, not confirmed")),
)
KEEP, ADJUST, REDESIGN = "keep", "adjust", "redesign"
RECOMMENDATIONS = (
    (KEEP, _("Keep the identity as it is")),
    (ADJUST, _("Adjust part of it")),
    (REDESIGN, _("Redesign")),
)
DIRECTION_FIELDS = (
    ("name", _("Name")),
    ("rationale", _("Why this direction")),
    ("colours", _("Colours")),
    ("typography", _("Typography")),
    ("graphics", _("Graphic language")),
    ("photos", _("Photo treatment")),
    ("templates", _("Templates")),
)
DIRECTION_LINKS = (("moodboard", _("Link to the moodboard")), ("preview", _("Link to the applied previews")))
_HEX = re.compile(r"#[0-9a-fA-F]{6}\b")


def swatches(direction):
    """The colours written as #RRGGBB in a direction, to show them painted next to their code."""
    return _HEX.findall(direction.get("colours", ""))


def _clean_directions(given):
    directions = []
    for number in range(1, MAX_DIRECTIONS + 1):
        texts = {key: text for key, _label in DIRECTION_FIELDS if (text := _text(given, f"direction{number}_{key}"))}
        links = {key: link for key, _label in DIRECTION_LINKS
                 if (link := clean_link(given.get(f"direction{number}_{key}")))}
        if not texts and not links:
            continue
        if not texts.get("name") or not texts.get("rationale"):
            raise DomainError("Each visual direction needs a name and the reason for it.")
        directions.append({**texts, **links})
    return directions


def _clean_identity(given):
    audit = {}
    for key, _label in AUDIT_POINTS:
        verdict, note = str(given.get(f"audit_{key}") or ""), _text(given, f"audit_{key}_note")
        if verdict not in dict(VERDICTS):
            verdict = ""
        if verdict or note:
            audit[key] = {"verdict": verdict, "note": note}
    recommendation = str(given.get("recommendation") or "")
    return {
        **_texts(given, IDENTITY_BRIEFING + IDENTITY_DIAGNOSIS),
        "audit": audit,
        "recommendation": recommendation if recommendation in dict(RECOMMENDATIONS) else "",
        "reason": _text(given, "reason"),
        "directions": _clean_directions(given),
    }


def _check_identity(content):
    if not content.get("recommendation") or not content.get("reason"):
        raise DomainError("Choose the recommendation and write the reason before you send it.")
    if any(row["verdict"] == "problem" and not row["note"] for row in content.get("audit", {}).values()):
        raise DomainError("Describe each problem you marked.")
    directions = len(content.get("directions") or [])
    if content["recommendation"] == REDESIGN and directions < 2:  # BRD-006: 2 or 3 directions
        raise DomainError("A redesign needs 2 or 3 visual directions.")
    if content["recommendation"] == KEEP and directions:  # BRD-005: no rebrand when it is not needed
        raise DomainError("The recommendation is to keep the identity, so remove the visual directions.")


IDENTITY = Document("identity", IdentityVersion, _clean_identity, _check_identity, "client_identity")
DOCUMENTS = {document.code: document for document in (STRATEGY, IDENTITY)}
