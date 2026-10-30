"""Convert the Excel parameter sheet into nested scenario dictionaries.

Input is the user's parameter workbook (one column per scenario plus default, description,
activity and location columns). Output is {scenario: {parameter: entry}}, validated. A parameter
listed in several rows (e.g. one row per location) yields a list of entries, one per row.
"""

from itertools import product
from numbers import Real
from os import PathLike
from typing import Any

import pandas as pd

from ..transform.handlers import DEFAULT_BASED_PARAMETERS
from ..transform.parametrization import MAPPING_FILE
from ..utils.load_utils import load_yaml
from ..utils.parameter_scope_utils import (
    GLOBAL_LOCATION,
    TERM_SEPARATOR,
    activity_terms,
    has_location,
    is_blank,
    scope_cell_problems,
    split_terms,
)

IGNORED_PARAMETER_COLUMNS = {"default", "description", "location", "activity"}

# One Excel row: (parameter name, scenario value, default, location, activity)
Row = tuple[str, Any, Any, Any, Any]


def _location_key(location: Any) -> str:
    """Return a comparable location key; blank and "global" both mean every location."""
    return (
        f"{TERM_SEPARATOR} ".join(split_terms(location))
        if has_location(location)
        else GLOBAL_LOCATION
    )


def _activity_key(activity: Any) -> str:
    """Return a comparable activity key; blank means every activity."""
    return f"{TERM_SEPARATOR} ".join(activity_terms(activity))


def _validate_parameter_types(scenario_name: object, rows: list[Row]) -> None:
    """
    Validate that scenario parameter values are blank or numeric.

    Args:
        scenario_name (object): Scenario identifier used in validation messages.
        rows (list[Row]): Rows of the scenario as (name, value, default, location, activity).

    Raises:
        ValueError: If any parameter value is neither blank nor numeric.
    """
    invalid_parameters = [
        f'Scenario "{scenario_name}", parameter "{name}", value {value} '
        f"(type: {type(value).__name__})"
        for name, value, *_ in rows
        if not pd.isna(value) and not isinstance(value, Real)
    ]

    if invalid_parameters:
        error_message = (
            "Parameter values must be either blank or numeric. Invalid values found:\n"
            + "\n".join(invalid_parameters)
        )
        raise ValueError(error_message)


def _validate_parameter_bounds(
    scenario_name: object, rows: list[Row], share_groups: dict[str, str]
) -> None:
    """
    Validate parameter bounds for a single scenario.

    Args:
        scenario_name (object): Scenario identifier used in validation messages.
        rows (list[Row]): Rows of the scenario as (name, value, default, location, activity).
        share_groups (dict[str, str]): Parameter name to share group (parameter_mapping.yml).

    Raises:
        ValueError: If any numeric value is outside [0, 1] or the values of one share group,
            location and activity scope sum to more than 1.
    """
    invalid_parameters: list[str] = []
    # Parameters of a share group split the same original flow, so their values are
    # validated collectively per location and activity scope.
    shares: dict[tuple[str, str, str], list[tuple[str, float]]] = {}

    for name, value, _, location, activity in rows:
        if pd.isna(value):
            continue

        # Types were validated before, so every non-blank value is numeric here.
        if not 0 <= value <= 1:
            invalid_parameters.append(
                f'Scenario "{scenario_name}", parameter "{name}", value {value}'
            )

        if name in share_groups:
            share_key = (share_groups[name], _location_key(location), _activity_key(activity))
            shares.setdefault(share_key, []).append((name, float(value)))

    error_parts = []
    for (group, location, activity), components in shares.items():
        total = sum(value for _, value in components)
        if total > 1:
            error_parts.append(
                f"The sum of parameters in share group '{group}' is greater than 1:\n"
                + f'Scenario "{scenario_name}", location "{location}", '
                + f'activity "{activity}", '
                + f"total {total}, components: "
                + ", ".join(f"{name}={value}" for name, value in components)
            )
    if invalid_parameters:
        error_parts.append(
            "Parameter values outside the allowed range [0, 1] were found in the Excel file:\n"
            + "\n".join(invalid_parameters)
        )
    if error_parts:
        raise ValueError("\n\n".join(error_parts))


def _validate_ore_grade_defaults(scenario_name: object, rows: list[Row]) -> None:
    """
    Validate that every active ore-grade parameter has a default ore grade.

    Ore-grade handlers compute the change from the default to the scenario ore grade, so an
    active ore-grade value without a default can never be applied.

    Args:
        scenario_name (object): Scenario identifier used in validation messages.
        rows (list[Row]): Rows of the scenario as (name, value, default, location, activity).

    Raises:
        ValueError: If an active ore-grade parameter has a blank or zero default.
    """
    missing_defaults = [
        f'Scenario "{scenario_name}", parameter "{name}", value {value}'
        for name, value, default, *_ in rows
        if name in DEFAULT_BASED_PARAMETERS
        and not is_blank(value)
        and value != 0
        and (is_blank(default) or default == 0)
    ]
    if missing_defaults:
        raise ValueError(
            "Ore-grade parameters need a default ore grade to calculate the change. "
            "Missing defaults found:\n" + "\n".join(missing_defaults)
        )


def _scope_combinations(location: Any, activity: Any) -> list[tuple[str, str]]:
    """Return every (location, activity substring) pair a row applies to ("" = any)."""
    locations = split_terms(location) if has_location(location) else [GLOBAL_LOCATION]
    return list(product(locations, activity_terms(activity) or [""]))


def _validate_unique_locations(rows: list[Row]) -> None:
    """
    Validate that a parameter is not listed twice for the same activity and location.

    Cells with several entries ("CN; CL") count as one row per combination of entries.

    Args:
        rows (list[Row]): Rows of the parameter sheet as (name, value, default, location, activity).

    Raises:
        ValueError: If a parameter appears in several rows with the same activity and location.
    """
    seen: set[tuple[str, str, str]] = set()
    duplicates: list[str] = []
    for name, _, _, location, activity in rows:
        for scope_location, scope_activity in _scope_combinations(location, activity):
            key = (name, scope_location, scope_activity)
            if key in seen:
                duplicates.append(
                    f'Parameter "{name}", location "{scope_location}", activity "{scope_activity}"'
                )
            seen.add(key)

    if duplicates:
        raise ValueError(
            "Parameters listed more than once for the same location and activity were found in "
            "the Excel file:\n" + "\n".join(duplicates)
        )


def _validate_scope_cells(rows: list[Row]) -> None:
    """
    Validate the format of the location and activity cells ("CN; CL").

    Args:
        rows (list[Row]): Rows of the parameter sheet as (name, value, default, location, activity).

    Raises:
        ValueError: If a cell has an empty entry (e.g. "CN;;CL"), lists an entry twice or
            combines "global" with other locations.
    """
    problems = [
        f'Parameter "{name}": {problem}'
        for name, _, _, location, activity in rows
        for problem in scope_cell_problems(location, activity)
    ]
    if problems:
        raise ValueError(
            "Invalid location or activity cells found in the Excel file (separate several "
            f'entries with "{TERM_SEPARATOR} "):\n' + "\n".join(problems)
        )


def _warn_unknown_parameters(parameter_names: list[str], known: set[str]) -> None:
    """Print a warning for parameter names that are not defined in parameter_mapping.yml."""
    unknown = list(dict.fromkeys(name for name in parameter_names if name not in known))
    if unknown:
        print(
            "Warning: The following parameters are not defined in parameter_mapping.yml and "
            f"will be ignored: {unknown}"
        )


def _entry(value: Any, default: Any, location: Any, activity: Any) -> dict[str, Any]:
    """Return one parameter entry as consumed by apply_parameters."""
    return {
        "value": value,
        "default": default,
        "location": location,
        "activity": None if is_blank(activity) else str(activity).strip(),
        # Excel values are applied as the difference to the default.
        "relative_to_default": True,
    }


def _group_entries(rows: list[Row]) -> dict[str, dict[str, Any] | list[dict[str, Any]]]:
    """Group rows by parameter name: one entry per parameter, or a list for repeated names."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for name, value, default, location, activity in rows:
        grouped.setdefault(name, []).append(_entry(value, default, location, activity))
    return {
        name: entries[0] if len(entries) == 1 else entries for name, entries in grouped.items()
    }


def _is_active(value: Any) -> bool:
    """Return True for a value that is neither blank nor zero."""
    return not is_blank(value) and value != 0


def extract_parameter_excel(
    filepath: str | PathLike[str],
    sheet_name: str | int = "parameters",
    scenario_name: str = "all",
) -> dict[str, dict[str, Any]]:
    """
    Convert an Excel parameter sheet into a nested scenario dictionary.

    A parameter listed in several rows (e.g. one per location or activity) yields a list of
    entries in row order; rows are prioritised by scope when applied (see apply_parameters).

    Args:
        filepath (str | PathLike[str]): Path to the Excel file.
        sheet_name (str | int): Name or index of the sheet to read. Defaults to "parameters".
        scenario_name (str): Scenario used by the pipeline. When not "all", per-scenario
            extraction count is printed only for the matching scenario.

    Returns:
        dict[str, dict[str, Any]]: Mapping of scenario name to parameter name to an entry
            dictionary ("value", "default", "location", "activity", "relative_to_default"), or
            to a list of such entries for parameters listed in several rows.

    Raises:
        FileNotFoundError: If the Excel file does not exist.
        ValueError: If parameter values are non-numeric, outside [0, 1], a share group of one
            location and activity sums to more than 1, an active ore grade has no default, or a
            parameter is listed twice for the same location and activity.
    """
    print("\n" "Extracting parameter assumptions...\n" "-----------------------------------")

    df = pd.read_excel(filepath, sheet_name=sheet_name)

    param_col = df.columns[0]
    # Blank rows (e.g. spacing in the sheet) carry no parameter.
    df = df[~df[param_col].map(is_blank)].reset_index(drop=True)
    parameter_names = [str(name).strip() for name in df[param_col]]

    # Metadata columns are excluded from scenarios, but defaults, locations and activities are
    # kept per row.
    def _metadata_column(column_name: str) -> list[Any]:
        column = next(
            (col for col in df.columns[1:] if str(col).strip().lower() == column_name), None
        )
        return list(df[column]) if column is not None else [None] * len(df)

    default_values = _metadata_column("default")
    location_values = _metadata_column("location")
    activity_values = _metadata_column("activity")

    # Default values have to be between 0 and 1
    invalid_defaults = [
        f'Parameter "{name}", default {value}'
        for name, value in zip(parameter_names, default_values)
        if isinstance(value, Real) and not pd.isna(value) and not 0 <= value <= 1
    ]
    if invalid_defaults:
        raise ValueError(
            "Default values outside the allowed range [0, 1] were found in the Excel file:\n"
            + "\n".join(invalid_defaults)
        )

    scope_rows = [
        (name, None, None, location, activity)
        for name, location, activity in zip(parameter_names, location_values, activity_values)
    ]
    _validate_scope_cells(scope_rows)
    _validate_unique_locations(scope_rows)
    mapped_parameters: dict[str, Any] = (load_yaml(MAPPING_FILE) or {}).get("parameters", {})
    _warn_unknown_parameters(parameter_names, set(mapped_parameters))
    share_groups = {
        name: data["share_group"]
        for name, data in mapped_parameters.items()
        if isinstance(data, dict) and data.get("share_group")
    }

    scenarios: dict[str, dict[str, Any]] = {}
    for scenario in df.columns[1:]:
        if str(scenario).strip().lower() in IGNORED_PARAMETER_COLUMNS:
            continue

        rows: list[Row] = list(
            zip(parameter_names, df[scenario], default_values, location_values, activity_values)
        )

        # Parameter values have to be numeric or blank
        _validate_parameter_types(scenario, rows)
        # Parameter values have to be between 0 and 1
        _validate_parameter_bounds(scenario, rows, share_groups)
        # Active ore grades need a default ore grade
        _validate_ore_grade_defaults(scenario, rows)

        scenarios[scenario] = _group_entries(rows)

        active_count = sum(1 for _, value, *_ in rows if _is_active(value))
        if scenario_name == "all" or str(scenario) == str(scenario_name):
            print(f'For scenario "{scenario}", {active_count} parameters have been extracted.')

    return scenarios
