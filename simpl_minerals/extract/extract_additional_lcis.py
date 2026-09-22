"""Extract additional LCI activities from Excel file and convert to wurst format."""

import contextlib
import io
from pathlib import Path
from typing import Any

import pandas as pd
import bw2data as bd

import bw2io as bi

from ..utils.parameter_value_utils import resolve_parameter_value


# Additional inventories live in simpl_minerals/data
ADDITIONAL_LCI_PATH = Path(__file__).parent.parent / "data" / "additional_inventories.xlsx"

# Some parameters depend on inventories stored on a different worksheet.
# Keep these sheets when the triggering parameter is enabled.
DEPENDENT_SHEETS_BY_PARAMETER: dict[str, set[str]] = {
    "electrification of equipment": {"mine electrification"},
}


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


def _match_exchanges_to_wurst_db(
    additional_activities: list[dict[str, Any]],
    bg_db: list[dict[str, Any]],
) -> None:
    """
    Match exchanges in additional activities to producers in a wurst background database.

    For each technosphere exchange, find a matching producer activity by reference product
    and location. Update the exchange with the producer's database and code for wurst linking.

    Args:
        additional_activities (list[dict[str, Any]]): Imported activities to link.
        bg_db (list[dict[str, Any]]): Background database in wurst format.

    Returns:
        None: Modifies activities in place.
    """
    # Build a direct lookup to avoid repeatedly scanning bg_db for each exchange.
    # Keep first hit per key to preserve deterministic behavior.
    provider_by_key: dict[tuple[str | None, str | None, str | None], dict[str, Any]] = {}
    for dataset in bg_db:
        key = (
            dataset.get("name"),
            dataset.get("reference product"),
            dataset.get("location"),
        )
        provider_by_key.setdefault(key, dataset)

    for activity in additional_activities:
        for exchange in activity.get("exchanges", []):
            if exchange.get("type") != "technosphere":
                continue

            producer = provider_by_key.get(
                (
                    exchange.get("name"),
                    exchange.get("product"),
                    exchange.get("location"),
                )
            )

            # Update exchange with matching producer's database and code
            if producer is not None:
                exchange["input"] = (producer.get("database"), producer.get("code"))
                exchange["database"] = producer.get("database")


def _is_entry_active(parameter_name: str, entry: dict[str, Any]) -> bool:
    """Return True when a parameter entry is applied (its effective value is not None)."""
    return (
        resolve_parameter_value(
            parameter_name,
            entry.get("value"),
            entry.get("default"),
            bool(entry.get("relative_to_default", False)),
            warn=False,
        )
        is not None
    )


def _should_import_sheet(
    sheet_name: str,
    parameters_dict: dict[str, Any],
) -> bool:
    """
    Determine whether a worksheet should be imported for the active scenario.

    Args:
        sheet_name (str): Name of the worksheet associated with an imported activity.
        parameters_dict (dict[str, Any]): Mapping of parameter names to the
            extracted parameter metadata for the active scenario. Each parameter entry
            can be either one dict or a list of dicts for region-specific assumptions.

    Returns:
        bool: True when the sheet should be imported. Sheets that do not correspond to
            a parameter are always imported. Parameter sheets are imported only when
            their "value" is neither blank nor zero.
    """
    if sheet_name not in parameters_dict:
        return True
    parameter_entry = parameters_dict[sheet_name]
    entries = parameter_entry if isinstance(parameter_entry, list) else [parameter_entry]
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if _is_entry_active(sheet_name, entry):
            return True
    return False


def _filter_activities_by_parameters(
    additional_activities: list[dict[str, Any]],
    parameters_dict: dict[str, Any],
) -> list[dict[str, Any]]:
    """
    Filter imported activities using the worksheet-name to parameter mapping.

    Args:
        additional_activities (list[dict[str, Any]]): Activities imported from the Excel
            file.
        parameters_dict (dict[str, Any]): Mapping of parameter names to the
            extracted parameter metadata for the active scenario.

    Returns:
        list[dict[str, Any]]: Activities whose worksheet is either always imported or
            enabled by the active parameter values.
    """
    required_sheets: set[str] = set()
    for parameter_name, required in DEPENDENT_SHEETS_BY_PARAMETER.items():
        param_entry = parameters_dict.get(parameter_name)
        if param_entry is None:
            continue
        entries = param_entry if isinstance(param_entry, list) else [param_entry]
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            if _is_entry_active(parameter_name, entry):
                required_sheets.update(required)
                break

    filtered_activities: list[dict[str, Any]] = []
    for activity in additional_activities:
        sheet_name = activity.get("worksheet name")
        if (
            sheet_name is None
            or sheet_name in required_sheets
            or _should_import_sheet(sheet_name, parameters_dict)
        ):
            filtered_activities.append(activity)
    return filtered_activities


def _dataset_identity(dataset: dict[str, Any]) -> tuple[str, str, str] | None:
    """Return a normalized (name, reference product, location) key for a dataset."""
    name = dataset.get("name")
    product = dataset.get("reference product") or dataset.get("product")
    location = dataset.get("location")

    if not (isinstance(name, str) and isinstance(product, str) and isinstance(location, str)):
        return None

    return (name.strip().lower(), product.strip().lower(), location.strip().lower())


def _remove_activities_existing_in_background(
    additional_activities: list[dict[str, Any]],
    bg_db: str | list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    """Drop additional activities that already exist in the background DB."""
    if bg_db is None:
        return additional_activities

    if isinstance(bg_db, str):
        background_datasets = list(bd.Database(bg_db))
    else:
        background_datasets = bg_db

    existing_identities = {
        identity
        for dataset in background_datasets
        if (identity := _dataset_identity(dataset)) is not None
    }

    return [
        activity
        for activity in additional_activities
        if (identity := _dataset_identity(activity)) is None or identity not in existing_identities
    ]


def extract_additional_lcis(
    excel_path: Path = ADDITIONAL_LCI_PATH,
    bg_db: str | list[dict[str, Any]] | None = None,
    parameters_dict: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """
    Extract additional LCI activities from Excel file and convert to wurst format,
    if they are relevant for the active parameters.

    Args:
        excel_path (Path): Path to the Excel file containing additional LCI activities.
            Defaults to 'data/additional_inventories.xlsx' relative to this script.
        bg_db (str | list[dict[str, Any]] | None): The background database used to match
            the additional activities. When a string, it is treated as a Brightway database
            name and passed to bw2io for linking. When a list of activity dicts (wurst format),
            bw2io string-based matching is skipped since linking is handled by wurst.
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
        # If bg_db is a brightway database name, match imported activities to it using bw2io's linking.
        if isinstance(bg_db, str):
            importer.match_database(bg_db)

    additional_activities = importer.data

    if parameters_dict is not None:
        additional_activities = _filter_activities_by_parameters(
            additional_activities, parameters_dict
        )

    additional_activities = _remove_activities_existing_in_background(
        additional_activities,
        bg_db,
    )

    # change keys to match wurst format (i.e., "reference product" to "product")
    _match_to_wurst_format(additional_activities)

    # If bg_db is a wurst list, match exchanges to producers in it
    if isinstance(bg_db, list):
        _match_exchanges_to_wurst_db(additional_activities, bg_db)

    return additional_activities
