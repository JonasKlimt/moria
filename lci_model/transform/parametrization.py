"""Map parameters and activity exchanges and modify exchange amount using parameter values."""

from pathlib import Path
from typing import Any

import pandas as pd

from .handlers import PARAMETER_HANDLERS
from ..utils.load_utils import load_yaml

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


def _extract_flow_targets(flow_spec: dict[str, Any]) -> list[tuple[str | None, str]]:
    """Extract flow targets as (exchange_type, flow_name) tuples from a flow specification.

    Supports both schemas:
    - Legacy: name/names at flow level.
    - Exchange-type grouped: technosphere/biosphere/production blocks with name/names.

    Args:
        flow_spec (dict[str, Any]): Flow mapping entry from parameter_mapping.yml.

    Returns:
        list[tuple[str | None, str]]: Resolved flow targets. The exchange type is
            None for legacy untyped mappings.
    """
    targets: list[tuple[str | None, str]] = []

    for exchange_type in ("technosphere", "biosphere", "production"):
        type_spec = flow_spec.get(exchange_type)
        if type_spec is None:
            continue

        if isinstance(type_spec, dict):
            type_names = _as_list(type_spec.get("names"))
            if not type_names:
                type_names = _as_list(type_spec.get("name"))
        else:
            # Allow shorthand like: technosphere: "all" or ["diesel", "electricity"]
            type_names = _as_list(type_spec)

        targets.extend((exchange_type, str(name)) for name in type_names)

    # Backward compatibility with legacy mapping format.
    if not targets:
        flow_names = _as_list(flow_spec.get("names"))
        if not flow_names:
            flow_names = _as_list(flow_spec.get("name"))
        targets.extend((None, str(name)) for name in flow_names)

    return targets


def _parse_parameter_entry(parameter_entry: Any) -> tuple[Any, Any | None, Any | None]:
    """
    Parse a parameter entry into scenario value, default value, and location.

    Args:
        parameter_entry (Any): Either a scalar value or a dict containing
            "value", optional "default", and optional "location".

    Returns:
        tuple[Any, Any | None, Any | None]: Scenario value, default value, and location.
            Location is None when not provided, or NaN when the Excel cell was empty.
    """
    if isinstance(parameter_entry, dict):
        return (
            parameter_entry.get("value"),
            parameter_entry.get("default"),
            parameter_entry.get("location"),
        )
    return parameter_entry, None, None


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
    if not parameter_location or str(parameter_location).strip().lower() == "global":
        return True
    return activity_location == parameter_location


def _append_parameter_change_comment(
    exchange: dict[str, Any],
    parameter_name: str,
    original_amount: Any,
) -> None:
    """
    Append a human-readable change note to an exchange comment field.

    Args:
        exchange (dict[str, Any]): Exchange dictionary to annotate.
        parameter_name (str): Name of the applied parameter.
        original_amount (Any): Exchange amount before modification.
    """
    original = float(original_amount)
    updated = float(exchange.get("amount", original_amount))

    change = updated - original

    formatted_change = f"{change:.6g}"
    unit = exchange.get("unit", "")
    comment_line = (
        f"Applying the parameter \"{parameter_name}\" changed this flow "
        f"by {formatted_change} {unit}."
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
) -> None:
    """
    Apply the parameter-specific handler to one exchange.

    Args:
        activity (dict[str, Any]): Activity dictionary, modified in place.
        exchange (dict[str, Any]): Exchange dictionary, modified in place.
        activities (list[dict[str, Any]]): Full list of activities.
        parameter_name (str): The name of the parameter to apply.
        parameter_value (Any): Scenario-specific parameter value.
        parameter_default_value (Any | None): Default parameter value from Excel.
        bg_db (str): Background database name.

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
    _append_parameter_change_comment(exchange, parameter_name, original_amount)


def apply_parameters(
    activities: list[dict[str, Any]],
    parameter_values: dict[str, Any],
    bg_db: str,
) -> list[dict[str, Any]]:
    """
    Apply parameter mappings from YAML to activity exchanges.

    Args:
        activities (list[dict[str, Any]]): List of activity dictionaries.
        parameter_values (dict[str, Any]): Parameter values for the active scenario.
            Supports both direct scalar values and dictionaries with "value"/"default".
        bg_db (str): Background database name.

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

    # Iterate through each parameter entry from the mapping configuration.
    for parameter_name, parameter_data in mapping.get("parameters", {}).items():
        # Skip parameters that are not active for this scenario.
        param_value, param_default_value, param_location = _parse_parameter_entry(
            parameter_values.get(parameter_name)
        )
        if param_value is None or pd.isna(param_value) or param_value == 0:
            continue

        parameter_applied += 1

        # Snapshot exchanges at parameter start so newly created exchanges are not
        # reprocessed by the same parameter in this pass.
        activity_exchanges_snapshot: dict[int, list[dict[str, Any]]] = {}
        for act_idx, act in enumerate(activities):
            activity_exchanges_snapshot[act_idx] = list(act.get("exchanges", []))

        # Prevent duplicate updates of the same exchange for one parameter.
        modified_exchanges: set[tuple[int, int]] = set()

        # Read all flow specifications declared for this parameter.
        flows = parameter_data.get("flows", [])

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
            flow_targets = _extract_flow_targets(flow_spec)

            # Iterate through all material-stage-flow combinations.
            for material_name in material_names:
                for stage_name in stage_names:
                    for flow_type, flow_name in flow_targets:
                        flow_name = flow_name.lower()

                        # Iterate through activities to find matching material and stage.
                        for activity_idx, activity in enumerate(activities):
                            activity_name = activity.get("name", "")

                            if not _matches_material(activity_name, material_name, material_aliases):
                                continue
                            if not _matches_stage(activity_name, stage_name, stage_aliases):
                                continue
                            if not _matches_location(activity.get("location"), param_location):
                                continue

                            exchanges_snapshot = activity_exchanges_snapshot[activity_idx]

                            # Evaluate only exchanges that existed before this parameter pass started.
                            for exchange_idx, exchange in enumerate(exchanges_snapshot):
                                exchange_name = exchange.get("name", "").lower()
                                exchange_type = exchange.get("type", "")

                                # Skip exchanges already modified for this parameter.
                                exchange_key = (activity_idx, exchange_idx)
                                if exchange_key in modified_exchanges:
                                    continue

                                # Respect optional exchange-type constraints from mapping.
                                if flow_type is not None and exchange_type != flow_type:
                                    continue

                                # Apply parameter when the flow selector matches.
                                if _matches_flow(exchange_name, flow_name):
                                    _apply_parameter_handlers(
                                        activity,
                                        exchange,
                                        activities,
                                        parameter_name,
                                        param_value,
                                        param_default_value,
                                        bg_db,
                                    )
                                    modified_exchanges.add(exchange_key)
                                    exchange_modifications += 1
    
    print(f"Applied {parameter_applied} parameters with {exchange_modifications} modifications made.")
    return activities