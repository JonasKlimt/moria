"""Extract additional LCI activities from Excel file and convert to wurst format."""

import contextlib
import io
from pathlib import Path
from typing import Any

import pandas as pd

import bw2io as bi


# Additional inventories live in lci_model/data
ADDITIONAL_LCI_PATH = Path(__file__).parent.parent / "data" / "additional_inventories.xlsx"


def _match_to_wurst_format(additional_activities: list[dict[str, Any]]) -> None:
    """
    Normalize imported exchanges to the keys expected by wurst.

    Args:
        additional_activities (list[dict[str, Any]]): Imported activities extracted from
            the Excel file.

    Returns:
        None: The function modifies the activities in place.
    """
    # Change "reference product" to "product" for consistency with wurst format
    for activity in additional_activities:
        for exchange in activity.get("exchanges", []):
            if "reference product" in exchange:
                exchange["product"] = exchange["reference product"]
                del exchange["reference product"]


def _should_import_sheet(
    sheet_name: str,
    parameters_dict: dict[str, dict[str, Any]],
) -> bool:
    """
    Determine whether a worksheet should be imported for the active scenario.

    Args:
        sheet_name (str): Name of the worksheet associated with an imported activity.
        parameters_dict (dict[str, dict[str, Any]]): Mapping of parameter names to the
            extracted parameter metadata for the active scenario.

    Returns:
        bool: True when the sheet should be imported. Sheets that do not correspond to
            a parameter are always imported. Parameter sheets are imported only when
            their "value" is neither blank nor zero.
    """
    if sheet_name not in parameters_dict:
        return True
    param_value = parameters_dict[sheet_name].get("value")
    return not pd.isna(param_value) and param_value != 0


def _filter_activities_by_parameters(
    additional_activities: list[dict[str, Any]],
    parameters_dict: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Filter imported activities using the worksheet-name to parameter mapping.

    Args:
        additional_activities (list[dict[str, Any]]): Activities imported from the Excel
            file.
        parameters_dict (dict[str, dict[str, Any]]): Mapping of parameter names to the
            extracted parameter metadata for the active scenario.

    Returns:
        list[dict[str, Any]]: Activities whose worksheet is either always imported or
            enabled by the active parameter values.
    """
    filtered_activities: list[dict[str, Any]] = []
    for activity in additional_activities:
        sheet_name = activity.get("worksheet name")
        if sheet_name is None or _should_import_sheet(sheet_name, parameters_dict):
            filtered_activities.append(activity)
    return filtered_activities


def extract_additional_lcis(
    excel_path: Path = ADDITIONAL_LCI_PATH,
    bg_db: str | None = None,
    parameters_dict: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """
    Extract additional LCI activities from Excel file and convert to wurst format,
    if they are relevant for the active parameters.

    Args:
        excel_path (Path): Path to the Excel file containing additional LCI activities.
            Defaults to 'data/additional_inventories.xlsx' relative to this script.
        bg_db (str | None): The brightway background database name used to match the
            additional activities.
        parameters_dict (dict[str, dict[str, Any]] | None): Mapping of parameter names
            to their value dicts
            (as returned by extract_parameter_excel for a single scenario).  When provided,
            sheets whose name matches a parameter with value None or 0 are skipped.
            Sheets not present in parameters_dict (e.g. the metadata sheet) are always imported.
            When None (default), all sheets are imported unchanged.

    Returns:
        list[dict[str, Any]]: Additional LCI activities in wurst format.
    """
    # Suppress verbose output emitted by bw2io during import and matching.
    redirect = contextlib.redirect_stdout(io.StringIO())
    redirect_stderr = contextlib.redirect_stderr(io.StringIO())

    with redirect, redirect_stderr:
        importer = bi.ExcelImporter(excel_path)
        importer.apply_strategies()
        importer.match_database(bg_db)

    additional_activities = importer.data

    if parameters_dict is not None:
        additional_activities = _filter_activities_by_parameters(
            additional_activities, parameters_dict
        )

    _match_to_wurst_format(additional_activities)

    return additional_activities
