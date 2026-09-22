"""Convert Excel parameter tables into nested scenario dictionaries."""

from os import PathLike
from numbers import Real
from typing import Any

import pandas as pd


IGNORED_PARAMETER_COLUMNS = {"default", "description", "location"}


def _validate_parameter_types(
    scenario_name: object,
    scenario_values: dict[str, Any],
) -> None:
    """
    Validate that scenario parameter values are blank or numeric.

    Args:
        scenario_name (object): Scenario identifier used in validation messages.
        scenario_values (dict[str, Any]): Mapping of parameter name to extracted value.

    Raises:
        ValueError: If any parameter value is neither blank nor numeric.
    """
    invalid_parameters: list[str] = []

    for parameter_name, value in scenario_values.items():
        if pd.isna(value):
            continue
        if not isinstance(value, Real):
            invalid_parameters.append(
                f'Scenario "{scenario_name}", parameter "{parameter_name}", value {value} (type: {type(value).__name__})'
            )

    if invalid_parameters:
        error_message = (
            "Parameter values must be either blank or numeric. Invalid values found:\n"
            + "\n".join(invalid_parameters)
        )
        raise ValueError(error_message)


def _validate_parameter_bounds(
    scenario_name: object,
    scenario_values: dict[str, Any],
) -> None:
    """
    Validate parameter bounds for a single scenario.

    Args:
        scenario_name (object): Scenario identifier used in validation messages.
        scenario_values (dict[str, Any]): Mapping of parameter name to extracted value.

    Raises:
        ValueError: If any numeric value is outside [0, 1] or tailings values sum to more than 1.
    """
    invalid_parameters: list[str] = []
    tailings_parameters: list[str] = []
    tailings_total = 0.0

    for parameter_name, value in scenario_values.items():
        if pd.isna(value):
            continue

        if isinstance(value, Real) and not 0 <= value <= 1:
            invalid_parameters.append(
                f'Scenario "{scenario_name}", parameter "{parameter_name}", value {value}'
            )

        # Tailings shares are validated collectively because multiple parameters can contribute.
        if isinstance(value, Real) and "tailings" in str(parameter_name).lower():
            tailings_total += float(value)
            tailings_parameters.append(f'{parameter_name}={value}')

    if invalid_parameters or tailings_total > 1:
        error_parts = []
        if tailings_total > 1:
            error_parts.append(
                "The sum of parameters containing 'tailings' is greater than 1:\n"
                + f'Scenario "{scenario_name}", tailings total {tailings_total}, '
                + f'components: {", ".join(tailings_parameters)}'
            )
        if invalid_parameters:
            error_parts.append(
                "Parameter values outside the allowed range [0, 1] were found in the Excel file:\n"
                + "\n".join(invalid_parameters)
            )
        error_message = "\n\n".join(error_parts)
        raise ValueError(error_message)


def extract_parameter_excel(
    filepath: str | PathLike[str],
    sheet_name: str | int = "parameters",
    scenario_name: str = "all",
) -> dict[str, dict[str, dict[str, Any]]]:
    """
    Convert an Excel parameter sheet into a nested scenario dictionary.

    Args:
        filepath (str | PathLike[str]): Path to the Excel file.
        sheet_name (str | int): Name or index of the sheet to read. Defaults to "parameters".
        scenario_name (str): Scenario used by the pipeline. When not "all", per-scenario
            extraction count is printed only for the matching scenario.

    Returns:
        dict[str, dict[str, dict[str, Any]]]: Mapping of scenario name to parameter name
            to a dictionary containing the scenario-specific "value" and the Excel
            "default" value.

    Raises:
        FileNotFoundError: If the Excel file does not exist.
        ValueError: If parameter values are non-numeric, outside [0, 1], or tailings total > 1.
    """
    print(
        "\n"
        "Extracting parameter assumptions...\n"
        "-----------------------------------"
    )

    df = pd.read_excel(filepath, sheet_name=sheet_name)

    param_col = df.columns[0]
    parameter_names = list(df[param_col])

    # Metadata columns are excluded from scenarios, but the default values are preserved per parameter.
    default_col = next(
        (col for col in df.columns[1:] if str(col).strip().lower() == "default"),
        None,
    )
    default_values = (
        dict(zip(parameter_names, df[default_col])) if default_col is not None else {}
    )

    location_col = next(
        (col for col in df.columns[1:] if str(col).strip().lower() == "location"),
        None,
    )
    location_values = (
        dict(zip(parameter_names, df[location_col])) if location_col is not None else {}
    )

    # Default values have to be between 0 and 1
    invalid_defaults = [
        f'Parameter "{name}", default {value}'
        for name, value in default_values.items()
        if isinstance(value, Real) and not pd.isna(value) and not 0 <= value <= 1
    ]
    if invalid_defaults:
        raise ValueError(
            "Default values outside the allowed range [0, 1] were found in the Excel file:\n"
            + "\n".join(invalid_defaults)
        )

    scenarios: dict[str, dict[str, dict[str, Any]]] = {}
    for scenario in df.columns[1:]:
        if str(scenario).strip().lower() in IGNORED_PARAMETER_COLUMNS:
            continue

        scenario_values: dict[str, Any] = dict(zip(parameter_names, df[scenario]))

        # Parameter values have to be numeric or blank
        _validate_parameter_types(scenario, scenario_values)
        # Parameter values have to be between 0 and 1
        _validate_parameter_bounds(scenario, scenario_values)

        scenarios[scenario] = {
            parameter_name: {
                "value": scenario_values.get(parameter_name),
                "default": default_values.get(parameter_name),
                "location": location_values.get(parameter_name),
                # Excel values are applied as the difference to the default.
                "relative_to_default": True,
            }
            for parameter_name in parameter_names
        }

        non_zero_non_na_count = sum(
            1 for param_dict in scenarios[scenario].values()
            if not pd.isna(param_dict["value"]) and param_dict["value"] != 0
        )
        if scenario_name == "all" or str(scenario) == str(scenario_name):
            print(
                f'For scenario "{scenario}", {non_zero_non_na_count} parameters have been extracted.'
            )

    return scenarios
