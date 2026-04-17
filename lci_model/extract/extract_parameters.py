"""Convert Excel parameter tables into Python dictionaries."""

from numbers import Real
from typing import Any, Dict
import pandas as pd


IGNORED_PARAMETER_COLUMNS = {"default", "description"}


def _validate_parameter_types(scenario_name: str, scenario_values: Dict[str, Any]) -> None:
    """Raise an error when parameter values are neither blank nor numeric."""
    invalid_parameters = []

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


def _validate_parameter_bounds(scenario_name: str, scenario_values: Dict[str, Any]) -> None:
    """Raise an error when values are outside [0, 1] or total tailings exceeds 1."""
    invalid_parameters = []
    tailings_parameters = []
    tailings_total = 0.0

    for parameter_name, value in scenario_values.items():
        # Skip validation for blank values
        if pd.isna(value):
            continue

        # Apply the same bounds check to all parameters.
        if isinstance(value, Real) and not 0 <= value <= 1:
            invalid_parameters.append(
                f'Scenario "{scenario_name}", parameter "{parameter_name}", value {value}'
            )

        # Additional check for tailings: sum of all tailings parameters must be <= 1.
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
    filepath,
    sheet_name="parameters",
    scenario_name: str = "all",
) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """
    Convert an Excel table into a Python dictionary of scenarios.
    
    Args:
        filepath (str): Path to the Excel file.
        sheet_name (str or int): Name or index of the sheet to read. Default is "parameters".
        scenario_name (str): Scenario used by the pipeline. When not "all", per-scenario
            extraction count is printed only for the matching scenario.
    Returns:
        dict: A dictionary where keys are scenario names and values are dictionaries
              mapping parameter names to dictionaries with two keys:
              - "value": the scenario value for the parameter
              - "default": the value from the "default" column for that parameter (if available)
    Raises:
        FileNotFoundError: If the Excel file does not exist.
        pd.errors.EmptyDataError: If the Excel file is empty.
        ValueError: If there is an issue reading the Excel file.
    """
    print(
        "\n"
        "Extracting parameter assumptions...\n"
        "-----------------------------------"
    )

    try:
        # Read Excel
        df = pd.read_excel(filepath, sheet_name=sheet_name)
        
        # First column = parameter names
        param_col = df.columns[0]
        parameter_names = list(df[param_col])

        # Identify the "default" column (case-insensitive) and create a mapping of parameter names to default values
        default_col = next(
            (col for col in df.columns[1:] if str(col).strip().lower() == "default"),
            None,
        )
        default_values = (
            dict(zip(parameter_names, df[default_col])) if default_col is not None else {}
        )

        # Build dictionary for scenarios, excluding non-scenario metadata columns.
        scenarios = {}
        for scenario in df.columns[1:]:
            if str(scenario).strip().lower() in IGNORED_PARAMETER_COLUMNS:
                continue

            scenario_values = dict(zip(parameter_names, df[scenario]))

            # Check if parameter values are valid (either blank or numeric) and within bounds [0, 1]
            _validate_parameter_types(scenario, scenario_values)
            _validate_parameter_bounds(scenario, scenario_values)

            scenarios[scenario] = {
                parameter_name: {
                    "value": scenario_values.get(parameter_name),
                    "default": default_values.get(parameter_name),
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
    
    except FileNotFoundError as e:
        print(f"Excel parameter file not found: {e}")
        raise
    except pd.errors.EmptyDataError as e:
        print(f"Excel parameter file is empty: {e}")
        raise
    except ValueError as e:
        print(f"Value error while reading Excel parameter file: {e}")
        raise
