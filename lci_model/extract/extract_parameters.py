"""Convert Excel parameter tables into Python dictionaries."""

from typing import Any, Dict
import pandas as pd


def extract_parameter_excel(filepath, sheet_name="parameters") -> Dict[str, Dict[str, Dict[str, Any]]]:
    """
    Convert an Excel table into a Python dictionary of scenarios.
    
    Args:
        filepath (str): Path to the Excel file.
        sheet_name (str or int): Name or index of the sheet to read. Default is "parameters".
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
    print(f"Extracting parameters from Excel file: {filepath} (sheet: {sheet_name})")
    # TODO: add a first sheet in excel that is skipped explaining how parameters work
    # e.g., if zero or none vlaue = parameter will be skipped, ore grade needs a default value to be applied, etc.
    # all following sheets should be read as parameter sheets and converted to dictionaries

    try:
        # Read Excel
        df = pd.read_excel(filepath, sheet_name=sheet_name)
        
        # First column = parameter names
        param_col = df.columns[0]
        
        parameter_names = list(df[param_col])
        default_col = next(
            (col for col in df.columns[1:] if str(col).strip().lower() == "default"),
            None,
        )
        default_values = (
            dict(zip(parameter_names, df[default_col])) if default_col is not None else {}
        )

        # Build dictionary for scenarios, excluding the default column itself.
        scenarios = {}
        for scenario in df.columns[1:]:
            if default_col is not None and scenario == default_col:
                continue

            scenario_values = dict(zip(parameter_names, df[scenario]))
            scenarios[scenario] = {
                parameter_name: {
                    "value": scenario_values.get(parameter_name),
                    "default": default_values.get(parameter_name),
                }
                for parameter_name in parameter_names
            }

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
