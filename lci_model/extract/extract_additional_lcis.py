"""Extract additional LCI activities from Excel file and convert to wurst format."""

import contextlib
import io
from pathlib import Path
from typing import Dict, List

import pandas as pd

import bw2io as bi


# Additional inventories live in lci_model/data
ADDITIONAL_LCI_PATH = Path(__file__).parent.parent / "data" / "additional_inventories.xlsx"


def _match_to_wurst_format(additional_activities) -> None:
    """
    Convert the additional activities to wurst format.

    Args:
        additional_activities: The raw additional activities extracted from the Excel file.
    Returns:
        nothing: The additional activities are modified in place to match wurst format.
    """
    # Change "reference product" to "product" for consistency with wurst format
    for activity in additional_activities:
        for exchange in activity.get("exchanges", []):
            if "reference product" in exchange:
                exchange["product"] = exchange["reference product"]
                del exchange["reference product"]
    return


def _should_import_sheet(sheet_name: str, parameters_dict: Dict) -> bool:
    """Return True if a sheet should be imported.

    Sheets whose name is not in parameters_dict (e.g. the metadata/database-name
    sheet) are always imported.  Parameter sheets are only imported when their
    value is not None and not 0.
    """
    if sheet_name not in parameters_dict:
        return True
    param_value = parameters_dict[sheet_name].get("value")
    return not pd.isna(param_value) and param_value != 0



def _filter_activities_by_parameters(
    additional_activities: List[Dict], parameters_dict: Dict
) -> List[Dict]:
    """Filter imported activities based on the worksheet-name to parameter mapping."""
    filtered_activities = []
    for activity in additional_activities:
        sheet_name = activity.get("worksheet name")
        if sheet_name is None or _should_import_sheet(sheet_name, parameters_dict):
            filtered_activities.append(activity)
    return filtered_activities


def extract_additional_lcis(
    excel_path: Path = ADDITIONAL_LCI_PATH,
    bg_db: str = None,
    parameters_dict: Dict = None,
) -> List[Dict]:
    """
    Extract additional LCI activities from Excel file and convert to wurst format,
    if they are relevant for the active parameters.

    Args:
        excel_path (Path): Path to the Excel file containing additional LCI activities.
            Defaults to 'data/additional_inventories.xlsx' relative to this script.
        bg_db (str): The brightway background database name to match the additional activities to.
        parameters_dict (Dict, optional): Mapping of parameter names to their value dicts
            (as returned by extract_parameter_excel for a single scenario).  When provided,
            sheets whose name matches a parameter with value None or 0 are skipped.
            Sheets not present in parameters_dict (e.g. the metadata sheet) are always imported.
            When None (default), all sheets are imported unchanged.
    Returns:
        List[Dict]: List of additional LCI activities in wurst format.
    """
    # Used to suppress print output
    redirect = contextlib.redirect_stdout(io.StringIO())
    redirect_stderr = contextlib.redirect_stderr(io.StringIO())

    # Extract additional activities from Excel file using bw2io's ExcelImporter
    with redirect, redirect_stderr: # suppress print output from bw2io
        importer = bi.ExcelImporter(excel_path)
        importer.apply_strategies()
        importer.match_database(bg_db)
    # Extract the activities as a list of dictionaries
    additional_activities = importer.data

    # Only keep activities from parameter sheets that are active (value not None and not 0).
    if parameters_dict is not None:
        additional_activities = _filter_activities_by_parameters(
            additional_activities, parameters_dict
        )

    # Convert to wurst format
    _match_to_wurst_format(additional_activities)

    return additional_activities
