"""Helpers for the activity / location scope of a parameter row.

A row can be scoped by activity-name substrings, by locations, by both or by neither; several
substrings or locations in one cell are separated by ";". The more specific a row, the earlier it
is applied (see the TIER_* constants).
"""

from typing import Any

import pandas as pd

GLOBAL_LOCATION = "global"
TERM_SEPARATOR = ";"

# Application order of rows: the most specific scope first.
TIER_ACTIVITY_AND_LOCATION = 0
TIER_ACTIVITY = 1
TIER_LOCATION = 2
TIER_UNSCOPED = 3


def is_blank(value: Any) -> bool:
    """Return True for None, NaN and empty strings.

    Args:
        value: Any cell value.

    Returns:
        True when the value carries no information.
    """
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (list, tuple, set)):
        return not value
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def raw_terms(value: Any) -> list[str]:
    """Split a cell on TERM_SEPARATOR into stripped terms, keeping empty ones.

    Args:
        value: Cell value: blank, text such as "CN; CL" or a collection of terms.

    Returns:
        The stripped terms ([] for a blank cell); empty entries (as in "CN;;CL") are kept.
    """
    if is_blank(value):
        return []
    items = value if isinstance(value, (list, tuple, set)) else str(value).split(TERM_SEPARATOR)
    return [str(item).strip() for item in items]


def split_terms(value: Any) -> list[str]:
    """Return the non-empty terms of a cell (see `raw_terms`)."""
    return [term for term in raw_terms(value) if term]


def has_location(location: Any) -> bool:
    """Return True when a location filter restricts the activities.

    Args:
        location: Location cell: blank, "global", a location or several locations.

    Returns:
        False for blank and "global" (case-insensitive), True otherwise.
    """
    terms = [term.lower() for term in split_terms(location)]
    return bool(terms) and terms != [GLOBAL_LOCATION]


def activity_terms(activity: Any) -> list[str]:
    """Return the lowercase activity substrings of a cell (empty when blank).

    Args:
        activity: Activity cell of a parameter row, e.g. "copper; nickel".

    Returns:
        Substrings of which at least one has to be in an activity name.
    """
    return [term.lower() for term in split_terms(activity)]


def matches_activity(activity_name: str, activity: Any) -> bool:
    """Return True when the name contains any activity substring (or the cell is blank).

    Args:
        activity_name: Name of the candidate activity.
        activity: Activity cell of a parameter row.

    Returns:
        Whether the activity name fits the cell.
    """
    terms = activity_terms(activity)
    name = activity_name.lower()
    return not terms or any(term in name for term in terms)


def scope_cell_problems(location: Any, activity: Any) -> list[str]:
    """Describe the formatting problems of the location and activity cells of one row.

    Args:
        location: Location cell.
        activity: Activity cell.

    Returns:
        One message per problem: an empty entry between separators, a repeated entry or
        "global" combined with other locations.
    """
    problems = []
    for column, cell in (("location", location), ("activity", activity)):
        terms = raw_terms(cell)
        lowered = [term.lower() for term in terms]
        if "" in terms:
            problems.append(f'{column} "{cell}" has an empty entry')
        if len(set(lowered)) < len(lowered) - lowered.count(""):
            problems.append(f'{column} "{cell}" lists an entry twice')
    if (
        GLOBAL_LOCATION in [term.lower() for term in raw_terms(location)]
        and len(raw_terms(location)) > 1
    ):
        problems.append(f'location "{location}" combines "global" with other locations')
    return problems


def scope_tier(location: Any, activity: Any) -> int:
    """Return the priority tier of a row (lower = more specific = applied first).

    Args:
        location: Location cell of the row.
        activity: Activity cell of the row.

    Returns:
        One of the TIER_* constants.
    """
    has_activity = bool(activity_terms(activity))
    if has_activity and has_location(location):
        return TIER_ACTIVITY_AND_LOCATION
    if has_activity:
        return TIER_ACTIVITY
    if has_location(location):
        return TIER_LOCATION
    return TIER_UNSCOPED


def describe_scope(activity: Any, location: Any) -> str:
    """Return the scope as text for log messages.

    Args:
        activity: Activity cell of the row.
        location: Location cell of the row.

    Returns:
        E.g. 'activity substring "copper" for location "CN"'.
    """
    parts = []
    if activity_terms(activity):
        parts.append(f'activity substring "{str(activity).strip()}"')
    if has_location(location):
        parts.append(f'location "{location}"')
    return " for ".join(parts) if parts else "all activities"
