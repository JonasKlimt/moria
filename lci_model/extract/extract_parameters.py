"""Convert Excel parameter tables into Python dictionaries."""

from typing import Dict
import pandas as pd


def extract_parameter_excel(filepath, sheet_name=0) -> Dict[str, Dict[str, float]]:
    """
    Convert an Excel table into a Python dictionary of scenarios.
    
    Args:
        filepath (str): Path to the Excel file.
        sheet_name (str or int): Name or index of the sheet to read. Default is 0 (first sheet).
    Returns:
        dict: A dictionary where keys are scenario names and values are dictionaries
              mapping parameter names to their values for that scenario.
    Raises:
        FileNotFoundError: If the Excel file does not exist.
        pd.errors.EmptyDataError: If the Excel file is empty.
        ValueError: If there is an issue reading the Excel file.
    """
    print(f"Extracting parameters from Excel file: {filepath} (sheet: {sheet_name})")
    
    try:
        # Read Excel
        df = pd.read_excel(filepath, sheet_name=sheet_name)
        
        # First column = parameter names
        param_col = df.columns[0]
        
        # Build dictionary
        scenarios = {}
        for scenario in df.columns[1:]:
            scenarios[scenario] = dict(zip(df[param_col], df[scenario]))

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
