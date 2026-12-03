"""Import the additional LCI activities used by new-technology parameters, in wurst format.

Input is data/additional_inventories.xlsx (one worksheet per inventory group), the active
parameters, the background database and the foreground activities. Output is the activities
needed by those parameters, linked to the background and, for the bioleaching substitution
credits, to the foreground.
"""

import contextlib
import copy
import io
from pathlib import Path
from typing import Any

import bw2io as bi

from ..utils.db_modification_utils import _get_bg_datasets
from ..utils.parameter_value_utils import resolve_parameter_value

# Additional inventories live in moria/data
ADDITIONAL_LCI_PATH = Path(__file__).parent.parent / "data" / "additional_inventories.xlsx"

# Parsed worksheets per (file path, modification time, Brightway background name), so each
# scenario of a run does not repeat the slow bw2io import and linking.
_IMPORT_CACHE: dict[tuple[str, float, str | None], list[dict[str, Any]]] = {}

# Some parameters depend on inventories stored on a different worksheet.
# Keep these sheets when the triggering parameter is enabled.
DEPENDENT_SHEETS_BY_PARAMETER: dict[str, set[str]] = {
    "electrification of equipment": {"mine electrification"},
}


# Ways to resolve multifunctionality; datasets tagged "(<option>)" in their name are variants
MULTIFUNCTIONALITY_OPTIONS: tuple[str, ...] = ("economic allocation", "substitution")
DEFAULT_MULTIFUNCTIONALITY = MULTIFUNCTIONALITY_OPTIONS[0]
# Variant used instead of an option's dataset when the foreground lacks datasets it links to
FALLBACK_TAGS: dict[str, str] = {"substitution": "substitution w/ ecoinvent activities"}


def validate_multifunctionality(multifunctionality: str) -> None:
    """Check that the multifunctionality option is supported.

    Args:
        multifunctionality: Requested way to resolve multifunctionality.

    Raises:
        ValueError: If the option is not in MULTIFUNCTIONALITY_OPTIONS.
    """
    if multifunctionality not in MULTIFUNCTIONALITY_OPTIONS:
        raise ValueError(
            f"Unknown multifunctionality '{multifunctionality}'. "
            f"Supported options: {list(MULTIFUNCTIONALITY_OPTIONS)}"
        )


def _split_variant_tag(name: str) -> tuple[str, str | None]:
    """Split a dataset name into its base name and its variant tag.

    Args:
        name: Dataset name, possibly ending in " (<tag>)".

    Returns:
        The name without the tag, and the tag (None for untagged names).
    """
    tags = (*MULTIFUNCTIONALITY_OPTIONS, *FALLBACK_TAGS.values())
    tag = next((t for t in tags if name.endswith(f" ({t})")), None)
    return (name if tag is None else name.removesuffix(f" ({tag})")), tag


def _identity(record: dict[str, Any], product_key: str) -> tuple[Any, ...]:
    """Return the (name, product, location, unit) of an activity or exchange."""
    return tuple(record.get(key) for key in ("name", product_key, "location", "unit"))


def _foreground_exchanges(
    activity: dict[str, Any], fallback: dict[str, Any]
) -> list[dict[str, Any]]:
    """Return the technosphere exchanges that only this variant has, not its fallback.

    Args:
        activity: Variant that links to foreground datasets.
        fallback: Variant of the same dataset that links to background datasets only.

    Returns:
        Exchanges of activity that have to be supplied by the foreground.
    """
    fallback_identities = {_identity(exc, "product") for exc in fallback.get("exchanges", [])}
    return [
        exchange
        for exchange in activity.get("exchanges", [])
        if exchange.get("type") == "technosphere"
        and _identity(exchange, "product") not in fallback_identities
    ]


def _link_to_foreground(
    exchanges: list[dict[str, Any]], fg_activities: list[dict[str, Any]]
) -> list[str]:
    """Link exchanges to foreground activities, only if all of them can be linked.

    Producers must match name, reference product, location and unit exactly.

    Args:
        exchanges: Technosphere exchanges, modified in place.
        fg_activities: Foreground database in wurst format.

    Returns:
        Names of the exchanges without a foreground producer; empty if all were linked.
    """
    producers = {_identity(activity, "reference product"): activity for activity in fg_activities}
    missing = [exc["name"] for exc in exchanges if _identity(exc, "product") not in producers]
    if missing:
        return missing

    for exchange in exchanges:
        producer = producers[_identity(exchange, "product")]
        # The export renames this link together with the foreground database
        exchange["input"] = (producer.get("database"), producer.get("code"))
        exchange["database"] = producer.get("database")
    return []


def _remove_variant_tag(activity: dict[str, Any], base_name: str) -> None:
    """Rename a variant dataset to its base name, in place."""
    suffix = activity["name"].removeprefix(base_name)
    activity["name"] = base_name
    # The production exchange carries the name too and is used for linking
    for exchange in activity.get("exchanges", []):
        exchange["name"] = exchange.get("name", "").removesuffix(suffix)


def _select_multifunctionality_variant(
    additional_activities: list[dict[str, Any]],
    multifunctionality: str,
    fg_activities: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Keep the datasets of the chosen multifunctionality variant and strip their tag.

    Datasets tagged with another option are dropped; untagged datasets pass through. If the
    chosen variant has a fallback (FALLBACK_TAGS), it is linked to the foreground, or replaced
    by the fallback when any of its foreground producers is missing.

    Args:
        additional_activities: Imported activities in wurst format.
        multifunctionality: The chosen option.
        fg_activities: Foreground database in wurst format.

    Returns:
        Activities without the tag in their names. Modifies the kept activities in place.
    """
    tagged = [(*_split_variant_tag(a.get("name", "")), a) for a in additional_activities]
    variants = {(base_name, tag): activity for base_name, tag, activity in tagged}
    fallback_tag = FALLBACK_TAGS.get(multifunctionality)

    selected: list[dict[str, Any]] = []
    for base_name, tag, activity in tagged:
        if tag is None:
            selected.append(activity)
            continue
        if tag != multifunctionality:
            continue

        fallback = variants.get((base_name, fallback_tag)) if fallback_tag else None
        if fallback is not None:
            missing = _link_to_foreground(_foreground_exchanges(activity, fallback), fg_activities)
            if missing:
                print(
                    f"'{base_name}': using the '{fallback_tag}' dataset, the foreground "
                    f"lacks: {missing}"
                )
                activity = fallback
            else:
                print(f"'{base_name}': substitution credits linked to the foreground.")

        _remove_variant_tag(activity, base_name)
        selected.append(activity)
    return selected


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

    existing_identities = {
        identity
        for dataset in _get_bg_datasets(bg_db)
        if (identity := _dataset_identity(dataset)) is not None
    }

    return [
        activity
        for activity in additional_activities
        if (identity := _dataset_identity(activity)) is None or identity not in existing_identities
    ]


def _import_worksheets(
    excel_path: Path, bg_db: str | list[dict[str, Any]] | None
) -> list[dict[str, Any]]:
    """Import and link all worksheets of the additional inventories file.

    Results are cached per file version and Brightway background, and a deep copy is
    returned so callers can modify the activities freely.

    Args:
        excel_path: Path to the additional inventories workbook.
        bg_db: Background database. Only a Brightway name is used for bw2io linking.

    Returns:
        Imported activities in bw2io format.
    """
    bw_name = bg_db if isinstance(bg_db, str) else None
    key = (str(excel_path), Path(excel_path).stat().st_mtime, bw_name)

    if key not in _IMPORT_CACHE:
        # Suppress verbose output emitted by bw2io during import and matching.
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            importer = bi.ExcelImporter(excel_path)
            importer.apply_strategies()
            if bw_name is not None:
                importer.match_database(bw_name)
        _IMPORT_CACHE[key] = importer.data

    return copy.deepcopy(_IMPORT_CACHE[key])


def extract_additional_lcis(
    excel_path: Path = ADDITIONAL_LCI_PATH,
    bg_db: str | list[dict[str, Any]] | None = None,
    parameters_dict: dict[str, Any] | None = None,
    multifunctionality: str = DEFAULT_MULTIFUNCTIONALITY,
    fg_activities: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Extract additional LCI activities from the Excel file in wurst format.

    Only activities relevant for the active parameters are returned.

    Args:
        excel_path: Path to the Excel file containing additional LCI activities. Defaults to
            'data/additional_inventories.xlsx' relative to this script.
        bg_db: The background database used to match the additional activities. A string is
            treated as a Brightway database name and passed to bw2io for linking. For a
            wurst list, exchanges are linked to it by name, product and location.
        parameters_dict: Parameters of one scenario (as returned by extract_parameter_excel).
            Sheets of parameters that are inactive are skipped; sheets not named after a
            parameter (e.g. the metadata sheet) are always imported. When None, all sheets
            are imported.
        multifunctionality: How multifunctionality is resolved, one of
            MULTIFUNCTIONALITY_OPTIONS. Selects among datasets tagged "(economic allocation)"
            or "(substitution)" in their name and removes the tag from the selected one.
        fg_activities: Foreground database in wurst format. With "substitution", the dataset
            crediting foreground activities is used if all of them are found here; otherwise
            (also when None) the one tagged "(substitution w/ ecoinvent activities)".

    Returns:
        Additional LCI activities in wurst format.

    Raises:
        ValueError: If multifunctionality is not a supported option.
    """
    validate_multifunctionality(multifunctionality)
    additional_activities = _import_worksheets(excel_path, bg_db)

    if parameters_dict is not None:
        additional_activities = _filter_activities_by_parameters(
            additional_activities, parameters_dict
        )

    # change keys to match wurst format (i.e., "reference product" to "product")
    _match_to_wurst_format(additional_activities)

    if isinstance(bg_db, list):
        _match_exchanges_to_wurst_db(additional_activities, bg_db)

    # After background linking, so that foreground links take precedence
    additional_activities = _select_multifunctionality_variant(
        additional_activities, multifunctionality, fg_activities or []
    )

    return _remove_activities_existing_in_background(additional_activities, bg_db)
