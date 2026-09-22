"""Map parameters and activity exchanges and modify exchange amount using parameter values."""

import os
import time
from pathlib import Path
from typing import Any

import pandas as pd

from .handlers import PARAMETER_HANDLERS
from ..utils.load_utils import load_yaml
from ..utils.parameter_value_utils import resolve_parameter_value

CONFIG_DIR = Path(__file__).parent.parent / "config"
MAPPING_FILE = CONFIG_DIR / "parameter_mapping.yml"
STAGE_ALIASES = CONFIG_DIR / "mineral_dataset_naming_convention.yml"


def _load_stage_aliases() -> dict[str, list[str]]:
    """
    Load stage aliases from the naming-convention configuration.

    Returns:
        dict[str, list[str]]: Mapping of stage key to accepted aliases.
    """
    data = load_yaml(STAGE_ALIASES)
    return data.get("stage_aliases", {})


def _load_material_aliases() -> dict[str, list[str]]:
    """
    Load material aliases from the naming-convention configuration.

    Returns:
        dict[str, list[str]]: Mapping of material key to accepted aliases.
    """
    data = load_yaml(STAGE_ALIASES)
    return data.get("material_aliases", {})


def _matches_material(
    activity_name: str,
    material_name: str,
    aliases: dict[str, list[str]],
) -> bool:
    """
    Check whether an activity name matches a configured material selector.

    Args:
        activity_name (str): Name of the candidate activity.
        material_name (str): Material selector from the mapping configuration.
        aliases (dict[str, list[str]]): Material alias configuration.

    Returns:
        bool: True when the activity name matches the material selector.
    """
    material_key = material_name.lower()
    if material_key == "all":
        return True

    activity_lower = activity_name.lower()
    material_aliases = aliases.get(material_key, [material_name])
    return any(alias.lower() in activity_lower for alias in material_aliases)


def _matches_stage(
    activity_name: str,
    stage_name: str,
    aliases: dict[str, list[str]],
) -> bool:
    """
    Check whether an activity name matches a configured stage selector.

    Args:
        activity_name (str): Name of the candidate activity.
        stage_name (str): Stage selector from the mapping configuration.
        aliases (dict[str, list[str]]): Stage alias configuration.

    Returns:
        bool: True when the activity name matches the stage selector.
    """
    activity_lower = activity_name.lower()
    stage_key = stage_name.lower()

    # If stage is "all", match when activity name contains any configured stage alias.
    if stage_key == "all":
        all_stage_aliases = [
            alias
            for _, alias_list in aliases.items()
            for alias in alias_list
        ]
        return any(alias.lower() in activity_lower for alias in all_stage_aliases)

    # Otherwise, check if activity name contains any alias for the specified stage
    stage_aliases = aliases.get(stage_key, [])
    return any(alias.lower() in activity_lower for alias in stage_aliases)

def _matches_flow(exchange_name: str, flow_name: str) -> bool:
    """
    Check whether an exchange matches a flow selector.

    Args:
        exchange_name (str): Name of the exchange flow.
        flow_name (str): Flow selector from the mapping configuration.

    Returns:
        bool: True when the flow selector is "all" or is contained in the exchange name.
    """
    return flow_name.lower() == "all" or flow_name.lower() in exchange_name.lower()


def _matches_any_exclusion(exchange_name: str, excluded_names: list[str]) -> bool:
    """
    Check whether an exchange matches any exclusion selector.

    Args:
        exchange_name (str): Name of the exchange flow (pre-lowercased).
        excluded_names (list[str]): Pre-lowercased exclusion selectors from the mapping configuration.

    Returns:
        bool: True when any exclusion selector is contained in the exchange name.
    """
    return any(excl in exchange_name for excl in excluded_names)


def _as_list(value: Any) -> list[Any]:
    """
    Normalize a value to list form.

    Args:
        value (Any): Input value that may be None, scalar, or list.

    Returns:
        list[Any]: Empty list for None, original list for list input, or one-item
            list for scalar input.
    """
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _extract_flow_targets(flow_spec: dict[str, Any]) -> list[tuple[str | None, str, list[str]]]:
    """Extract flow targets as (exchange_type, flow_name, excluded_names) tuples from a flow specification.

    Supports both schemas:
    - Legacy: names_included at flow level (no typed block).
    - Exchange-type grouped: technosphere/biosphere/production blocks with names_included and names_excluded.

    Args:
        flow_spec (dict[str, Any]): Flow mapping entry from parameter_mapping.yml.

    Returns:
        list[tuple[str | None, str, list[str]]]: Resolved flow targets. Each tuple contains the
            exchange type (None for untyped), the included flow name selector, and a pre-lowercased
            list of excluded name selectors.
    """
    targets: list[tuple[str | None, str, list[str]]] = []

    for exchange_type in ("technosphere", "biosphere", "production"):
        type_spec = flow_spec.get(exchange_type)
        if type_spec is None:
            continue

        if isinstance(type_spec, dict):
            type_names = _as_list(type_spec.get("names_included"))
            excluded_names = [str(e).lower() for e in _as_list(type_spec.get("names_excluded"))]
        else:
            # Allow shorthand like: technosphere: "all" or ["diesel", "electricity"]
            type_names = _as_list(type_spec)
            excluded_names = []

        targets.extend((exchange_type, str(name), excluded_names) for name in type_names)

    # Legacy mapping format: names_included at flow level (no typed block).
    if not targets:
        flow_names = _as_list(flow_spec.get("names_included"))
        targets.extend((None, str(name), []) for name in flow_names)

    return targets


def _parse_parameter_entry(
    parameter_entry: Any,
) -> tuple[Any, Any | None, Any | None, bool]:
    """
    Parse a parameter entry into scenario value, default value, location and delta flag.

    Args:
        parameter_entry (Any): Either a scalar value or a dict containing
            "value", optional "default", optional "location", and optional
            "relative_to_default" (True for Excel input, where the value is applied as
            the difference to the default).

    Returns:
        tuple[Any, Any | None, Any | None, bool]: Scenario value, default value, location,
            and whether the value is defined relative to the default. Location is None when
            not provided, or NaN when the Excel cell was empty.
    """
    if isinstance(parameter_entry, dict):
        return (
            parameter_entry.get("value"),
            parameter_entry.get("default"),
            parameter_entry.get("location"),
            bool(parameter_entry.get("relative_to_default", False)),
        )
    return parameter_entry, None, None, False


def _iter_parameter_entries(
    parameter_entry: Any,
) -> list[tuple[Any, Any | None, Any | None, bool]]:
    """Normalize one or many parameter entries to a list of parsed tuples."""
    if isinstance(parameter_entry, list):
        return [_parse_parameter_entry(entry) for entry in parameter_entry]
    if parameter_entry is None:
        return []
    return [_parse_parameter_entry(parameter_entry)]


def _matches_location(activity_location: Any, parameter_location: Any) -> bool:
    """
    Check whether an activity location matches a parameter location filter.

    Args:
        activity_location (Any): Location string of the candidate activity.
        parameter_location (Any): Location filter from the extracted parameter.
            NaN, None, empty string, or the string "global" (case-insensitive)
            all mean the parameter applies to every location.

    Returns:
        bool: True when the parameter should be applied to the activity.
    """
    if parameter_location is None:
        return True
    try:
        if pd.isna(parameter_location):
            return True
    except (TypeError, ValueError):
        pass
    if isinstance(parameter_location, (list, tuple, set)):
        return activity_location in parameter_location
    if not parameter_location or str(parameter_location).strip().lower() == "global":
        return True
    return activity_location == parameter_location


def _append_parameter_change_comment(
    exchange: dict[str, Any],
    parameter_name: str,
    original_amount: Any,
    value_note: str = "",
) -> None:
    """
    Append a human-readable change note to an exchange comment field.

    Args:
        exchange (dict[str, Any]): Exchange dictionary to annotate.
        parameter_name (str): Name of the applied parameter.
        original_amount (Any): Exchange amount before modification.
        value_note (str): Optional note on how the applied value was derived.
    """
    original = float(original_amount)
    updated = float(exchange.get("amount", original_amount))

    change = updated - original

    formatted_change = f"{change:.6g}"
    unit = exchange.get("unit", "")
    comment_line = (
        f"Applying the parameter \"{parameter_name}\" changed this flow "
        f"by {formatted_change} {unit}."
        f"{value_note}"
    )

    existing_comment = exchange.get("comment", "")
    if existing_comment is None:
        existing_comment = ""
    existing_comment = str(existing_comment)

    if existing_comment and not existing_comment.endswith("\n"):
        existing_comment += "\n"

    exchange["comment"] = f"{existing_comment}{comment_line}\n"


def _apply_parameter_handlers(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_name: str,
    parameter_value: Any,
    parameter_default_value: Any | None,
    bg_db: str,
    value_note: str = "",
) -> None:
    """
    Apply the parameter-specific handler to one exchange.

    Args:
        activity (dict[str, Any]): Activity dictionary, modified in place.
        exchange (dict[str, Any]): Exchange dictionary, modified in place.
        activities (list[dict[str, Any]]): Full list of activities.
        parameter_name (str): The name of the parameter to apply.
        parameter_value (Any): Value passed to the handler (the delta to the default for
            non-ore-grade Excel parameters).
        parameter_default_value (Any | None): Default parameter value from Excel.
        bg_db (str): Background database name.
        value_note (str): Optional note on how the applied value was derived, added to
            the exchange comment.

    Returns:
        None: Modifications are made in place.

    Raises:
        ValueError: If no handler function is defined for the given parameter name.
    """
    if parameter_name not in PARAMETER_HANDLERS:
        raise ValueError(f"No handler function defined for parameter: {parameter_name}")
    
    original_amount = exchange.get("amount", 0)
    handler = PARAMETER_HANDLERS[parameter_name]
    handler(
        activity,
        exchange,
        activities,
        parameter_value,
        bg_db,
        parameter_default_value=parameter_default_value,
        parameter_name=parameter_name,
    )
    _append_parameter_change_comment(exchange, parameter_name, original_amount, value_note)


def apply_parameters(
    activities: list[dict[str, Any]],
    parameter_values: dict[str, Any],
    bg_db: str | list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Apply parameter mappings from YAML to activity exchanges.

    Args:
        activities (list[dict[str, Any]]): List of activity dictionaries.
        parameter_values (dict[str, Any]): Parameter values for the active scenario.
            Supports both direct scalar values and dictionaries with "value"/"default".
        bg_db (str | list[dict[str, Any]]): Background database name or wurst list.

    Returns:
        list[dict[str, Any]]: Modified list of activity dictionaries.
    """
    print(
        "\n"
        "Transforming activities by applying parameters...\n"
        "-------------------------------------------------"
    )

    mapping: dict[str, Any] = load_yaml(MAPPING_FILE)
    stage_aliases = _load_stage_aliases()
    material_aliases = _load_material_aliases()
    parameter_applied = 0
    exchange_modifications = 0
    _start_time = time.time()
    profile_enabled = os.getenv("LCI_MODEL_PROFILE", "0") == "1"
    profile_param_seconds: dict[str, float] = {}
    profile_param_handlers: dict[str, int] = {}
    profile_handler_seconds = 0.0

    # Cache activity metadata used repeatedly across parameters.
    activity_names: list[str] = [activity.get("name", "") for activity in activities]
    activity_locations: list[Any] = [activity.get("location") for activity in activities]

    # Preselect activities that contain any known stage alias. Activities outside this
    # set can never match stage selectors and are skipped in the heavy inner loops.
    stage_candidate_indices: list[int] = [
        idx
        for idx, activity_name in enumerate(activity_names)
        if _matches_stage(activity_name, "all", stage_aliases)
    ]

    # Build reusable stage-specific candidate indexes once to reduce repeated
    # stage checks inside parameter loops.
    stage_indices_by_name: dict[str, list[int]] = {"all": stage_candidate_indices}
    for configured_stage in stage_aliases.keys():
        stage_key = configured_stage.lower()
        stage_indices_by_name[stage_key] = [
            idx
            for idx in stage_candidate_indices
            if _matches_stage(activity_names[idx], stage_key, stage_aliases)
        ]

    _setup_time = time.time() - _start_time

    # Iterate through each parameter entry from the mapping configuration.
    for parameter_name, parameter_data in mapping.get("parameters", {}).items():
        parameter_started = time.perf_counter() if profile_enabled else 0.0
        parameter_handler_calls = 0
        # Prevent duplicate updates of the same exchange across all entries
        # of one parameter (e.g., overlapping location lists).
        modified_exchanges: set[tuple[int, int]] = set()

        parameter_entries = _iter_parameter_entries(parameter_values.get(parameter_name))
        for (
            scenario_value,
            param_default_value,
            param_location,
            relative_to_default,
        ) in parameter_entries:
            # Excel values are applied as the delta to the default already in the inventories.
            # Skip inactive values (blank, zero, or not above the default) for this scenario.
            param_value = resolve_parameter_value(
                parameter_name, scenario_value, param_default_value, relative_to_default
            )
            if param_value is None:
                continue
            value_note = (
                f" (scenario value {scenario_value}, default "
                f"{0 if pd.isna(param_default_value) else param_default_value}, "
                f"applied value {param_value:.6g})"
                if relative_to_default and param_value != scenario_value
                else ""
            )

            parameter_applied += 1

            # Snapshot exchange counts at parameter-entry start. This preserves expected behavior:
            # exchanges added by earlier parameter entries are eligible for later entries, while
            # exchanges added during this pass are not reprocessed immediately.
            parameter_exchange_counts: list[int] = [
                len(act.get("exchanges", []))
                for act in activities
            ]

            # Read all flow specifications declared for this parameter.
            flows = parameter_data.get("flows", [])

            # Cache candidate activities per (material, stage, location) within this entry
            # pass so repeated flow selectors don't rescan the full database.
            candidate_activities_cache: dict[tuple[str, str, str], list[int]] = {}
            material_match_cache: dict[tuple[int, str], bool] = {}

            # For each flow specification, find matching activities and exchanges.
            for flow_spec in flows:
                # Support both a single 'material' and a list in 'materials'.
                material_names = flow_spec.get("materials", [])
                if not material_names:
                    material_value = flow_spec.get("material")
                    if material_value:
                        material_names = (
                            material_value
                            if isinstance(material_value, list)
                            else [material_value]
                        )

                # Support both a single 'stage' and a list in 'stages'.
                stage_names = flow_spec.get("stages", [])
                if not stage_names:
                    stage_value = flow_spec.get("stage")
                    if stage_value:
                        stage_names = stage_value if isinstance(stage_value, list) else [stage_value]

                # Resolve flow selectors including typed (technosphere/biosphere/production) forms.
                flow_targets = [
                    (flow_type, flow_name.lower(), excluded_names)
                    for flow_type, flow_name, excluded_names in _extract_flow_targets(flow_spec)
                ]

                # Iterate through all material-stage combinations and reuse matching activities
                # for all flow targets defined under that combination.
                for material_name in material_names:
                    material_name_str = str(material_name)
                    for stage_name in stage_names:
                        stage_name_str = str(stage_name)
                        stage_key = stage_name_str.lower()
                        location_key = str(param_location)
                        candidate_key = (material_name_str, stage_name_str, location_key)

                        candidate_indices = candidate_activities_cache.get(candidate_key)
                        if candidate_indices is None:
                            candidate_indices = []
                            stage_pool = stage_indices_by_name.get(stage_key)
                            if stage_pool is None:
                                stage_pool = [
                                    idx
                                    for idx in stage_candidate_indices
                                    if _matches_stage(activity_names[idx], stage_name_str, stage_aliases)
                                ]
                                stage_indices_by_name[stage_key] = stage_pool

                            for activity_idx in stage_pool:
                                activity_name = activity_names[activity_idx]

                                material_cache_key = (activity_idx, material_name_str.lower())
                                matches_material = material_match_cache.get(material_cache_key)
                                if matches_material is None:
                                    matches_material = _matches_material(
                                        activity_name,
                                        material_name_str,
                                        material_aliases,
                                    )
                                    material_match_cache[material_cache_key] = matches_material

                                if not matches_material:
                                    continue
                                if not _matches_location(activity_locations[activity_idx], param_location):
                                    continue
                                candidate_indices.append(activity_idx)
                            candidate_activities_cache[candidate_key] = candidate_indices

                        for flow_type, flow_name, excluded_names in flow_targets:
                            for activity_idx in candidate_indices:
                                activity = activities[activity_idx]
                                # Evaluate only exchanges that existed at parameter-entry start.
                                original_exchange_count = parameter_exchange_counts[activity_idx]
                                exchanges = activity.get("exchanges", [])

                                for exchange_idx in range(original_exchange_count):
                                    exchange = exchanges[exchange_idx]
                                    exchange_name = exchange.get("name", "").lower()
                                    exchange_type = exchange.get("type", "")

                                    # Skip exchanges already modified for this parameter-entry.
                                    exchange_key = (activity_idx, exchange_idx)
                                    if exchange_key in modified_exchanges:
                                        continue

                                    # Respect optional exchange-type constraints from mapping.
                                    if flow_type is not None and exchange_type != flow_type:
                                        continue

                                    # Apply parameter when the flow selector matches and no exclusion matches.
                                    if _matches_flow(exchange_name, flow_name) and not _matches_any_exclusion(exchange_name, excluded_names):
                                        handler_started = time.perf_counter() if profile_enabled else 0.0
                                        _apply_parameter_handlers(
                                            activity,
                                            exchange,
                                            activities,
                                            parameter_name,
                                            param_value,
                                            param_default_value,
                                            bg_db,
                                            value_note,
                                        )
                                        if profile_enabled:
                                            profile_handler_seconds += time.perf_counter() - handler_started
                                            parameter_handler_calls += 1
                                        modified_exchanges.add(exchange_key)
                                        exchange_modifications += 1

        if profile_enabled:
            profile_param_seconds[parameter_name] = time.perf_counter() - parameter_started
            profile_param_handlers[parameter_name] = parameter_handler_calls
    
    print(f"Applied {parameter_applied} parameters with {exchange_modifications} modifications made.")
    _total_time = time.time() - _start_time
    print(f"Parametrization completed in {_total_time:.2f}s (setup: {_setup_time:.4f}s, processing: {_total_time - _setup_time:.2f}s)")

    if profile_enabled:
        print("Profiling (LCI_MODEL_PROFILE=1):")
        sorted_params = sorted(profile_param_seconds.items(), key=lambda item: item[1], reverse=True)
        for parameter_name, seconds in sorted_params:
            handler_calls = profile_param_handlers.get(parameter_name, 0)
            print(f"  - {parameter_name}: {seconds:.3f}s ({handler_calls} handler calls)")
        print(f"  - Total handler time: {profile_handler_seconds:.3f}s")

    return activities