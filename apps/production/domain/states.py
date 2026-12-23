"""Content lifecycle rules, as plain data.

Source of truth: specs/technical/states-events.md (section "Content").
This file has no database or Django imports. Labels and messages are English
identifiers; the web layer translates them (see core/http.py).
"""

from apps.core.enums import LabeledEnum
from apps.core.exceptions import DomainError


class ContentState(LabeledEnum):
    """The states of a content piece."""
    DRAFT = ("draft", "Draft")
    PLANNED = ("planned", "Planned")
    IN_PRODUCTION = ("in_production", "In production")
    INTERNAL_REVIEW = ("internal_review", "Internal review")
    CLIENT_REVIEW = ("client_review", "Waiting for client")
    CHANGES_REQUESTED = ("changes_requested", "Changes requested")
    APPROVED = ("approved", "Approved")
    SCHEDULED = ("scheduled", "Scheduled")
    PUBLISHED = ("published", "Published")
    FAILED = ("failed", "Publishing failed")


class InvalidTransition(DomainError):
    """A state change the lifecycle does not allow."""


# Every change of state that is allowed at all. The edges added for the board (free drag, PRO-034 to PRO-042,
# states-events.md "Board moves") are marked; a drop that needs another step goes through these one by one.
ALLOWED_TRANSITIONS = {
    ContentState.DRAFT: {
        ContentState.PLANNED,
        ContentState.INTERNAL_REVIEW,  # board: a drop into Aprovação records the internal approval (G-56)
        ContentState.CHANGES_REQUESTED,  # board
    },
    ContentState.PLANNED: {
        ContentState.IN_PRODUCTION,
        ContentState.INTERNAL_REVIEW,  # board
        ContentState.CHANGES_REQUESTED,  # board
    },
    ContentState.IN_PRODUCTION: {
        ContentState.INTERNAL_REVIEW,
        ContentState.CHANGES_REQUESTED,  # board
    },
    ContentState.INTERNAL_REVIEW: {
        ContentState.IN_PRODUCTION,  # rejected internally
        ContentState.CLIENT_REVIEW,  # approved internally, client must approve
        ContentState.APPROVED,  # approved internally, client approval not required
        ContentState.CHANGES_REQUESTED,  # board
    },
    ContentState.CLIENT_REVIEW: {
        ContentState.APPROVED,
        ContentState.CHANGES_REQUESTED,
        ContentState.INTERNAL_REVIEW,  # edited while the client was reviewing
        ContentState.IN_PRODUCTION,  # board: moved back to work
    },
    ContentState.CHANGES_REQUESTED: {
        ContentState.IN_PRODUCTION,
        ContentState.INTERNAL_REVIEW,  # board: sent to Aprovação or Aprovado
    },
    ContentState.APPROVED: {
        ContentState.SCHEDULED,
        ContentState.INTERNAL_REVIEW,  # edited after approval
        ContentState.IN_PRODUCTION,  # board: moved back to work
        ContentState.CHANGES_REQUESTED,  # board: moved to Ajuste
        ContentState.CLIENT_REVIEW,  # the client undid her approval within the undo time (D-126)
    },
    ContentState.SCHEDULED: {
        ContentState.PUBLISHED,
        ContentState.FAILED,
        ContentState.APPROVED,  # unscheduled
    },
    ContentState.FAILED: {
        ContentState.SCHEDULED,  # retry
        ContentState.INTERNAL_REVIEW,  # edited after the failure
        ContentState.IN_PRODUCTION,  # board: moved back to work
        ContentState.PUBLISHED,  # board: published by hand with the link (PRO-041)
        ContentState.CHANGES_REQUESTED,  # board
    },
    ContentState.PUBLISHED: {ContentState.APPROVED},  # undo a publication recorded by mistake (PRO-025)
}

# The moves a person can trigger by hand. Everything else goes through a named
# decision (approve, schedule, ...) that needs its own input.
MANUAL_MOVES = {
    (ContentState.DRAFT, ContentState.PLANNED),
    (ContentState.PLANNED, ContentState.IN_PRODUCTION),
    (ContentState.CHANGES_REQUESTED, ContentState.IN_PRODUCTION),
    (ContentState.IN_PRODUCTION, ContentState.INTERNAL_REVIEW),
}

# What happens when a new version is saved (PRO-013).
RETURNS_TO_INTERNAL_REVIEW_ON_EDIT = {
    ContentState.CLIENT_REVIEW,
    ContentState.APPROVED,
    ContentState.FAILED,
}


def ensure_transition(current, target):
    """Raise InvalidTransition unless the change of state is allowed."""
    if target not in ALLOWED_TRANSITIONS[current]:
        raise InvalidTransition(
            "Cannot change from '{source}' to '{target}'.",
            source=current.label,
            target=target.label,
        )


def ensure_manual_move(current, target):
    """Raise InvalidTransition unless a person may move a piece from one state to another by hand."""
    if (current, target) not in MANUAL_MOVES:
        raise InvalidTransition(
            "Cannot move from '{source}' to '{target}' by hand.",
            source=current.label,
            target=target.label,
        )


def state_after_edit(current):
    """The state a piece should be in after a new version is saved."""
    if current == ContentState.SCHEDULED:
        raise InvalidTransition("Remove the schedule before editing the content.")
    if current == ContentState.PUBLISHED:
        raise InvalidTransition("Published content cannot be edited.")
    if current in RETURNS_TO_INTERNAL_REVIEW_ON_EDIT:
        return ContentState.INTERNAL_REVIEW
    return current
