"""Map parameters and activity exchanges and modify exchange amount using parameter values."""

from pathlib import Path
from typing import Any, Dict, List, Tuple

from .handlers import PARAMETER_HANDLERS
from ..extract.extract_additional_lcis import extract_additional_lcis
from ..utils.load_utils import load_yaml

CONFIG_DIR = Path(__file__).parent.parent / "config"
MAPPING_FILE = CONFIG_DIR / "parameter_mapping.yml"
STAGE_ALIASES = CONFIG_DIR / "mineral_dataset_naming_convention.yml"


def _load_stage_aliases() -> Dict[str, List[str]]:
    """Load stage aliases from YAML"""
    data = load_yaml(STAGE_ALIASES)
    return data.get("stage_aliases", {})

def _load_material_aliases() -> Dict[str, List[str]]:
    """Load material aliases from YAML."""
    data = load_yaml(STAGE_ALIASES)
    return data.get("material_aliases", {})

def _matches_material(activity_name: str, material_name: str, aliases: Dict[str, List[str]]) -> bool:
    """Return True if material alias or name matches the activity name."""
    material_key = material_name.lower()
    if material_key == "all":
        return True

    activity_lower = activity_name.lower()
    material_aliases = aliases.get(material_key, [material_name])
    return any(alias.lower() in activity_lower for alias in material_aliases)

def _matches_stage(activity_name: str, stage_name: str, aliases: Dict[str, List[str]]) -> bool:
    """Return True if the activity name contains any alias for the given stage."""
    activity_lower = activity_name.lower()
    stage_key = stage_name.lower()

    # If stage is "all", check if activity name contains any alias from any stage, to ensure it is a mineral processing activity
    if stage_key == "all":
        all_stage_aliases = [
            alias
            for key, alias_list in aliases.items()
            if key != "all"
            for alias in alias_list
        ]
        return any(alias.lower() in activity_lower for alias in all_stage_aliases)

    # Otherwise, check if activity name contains any alias for the specified stage
    stage_aliases = aliases.get(stage_key, [])
    return any(alias.lower() in activity_lower for alias in stage_aliases)

def _matches_flow(exchange_name: str, flow_name: str) -> bool:
    """Return True if the exchange name contains the flow name or if "all" flows are matched."""
    return flow_name.lower() == "all" or flow_name.lower() in exchange_name.lower()


def _as_list(value: Any) -> List[Any]:
    """Return value as list; wrap scalars and return empty list for None."""
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _extract_flow_targets(flow_spec: Dict[str, Any]) -> List[Tuple[str | None, str]]:
    """Extract flow targets as (exchange_type, flow_name) tuples from a flow specification.

    Supports both schemas:
    - Legacy: name/names at flow level.
    - Exchange-type grouped: technosphere/biosphere/production blocks with name/names.
    """
    targets: List[Tuple[str | None, str]] = []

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


def _parse_parameter_entry(parameter_entry: Any) -> Tuple[Any, Any]:
    """Return (scenario_value, default_value) from a parameter entry."""
    if isinstance(parameter_entry, dict):
        return parameter_entry.get("value"), parameter_entry.get("default")
    return parameter_entry, None


def _append_parameter_change_comment(exchange: dict, parameter_name: str, original_amount: Any) -> None:
    """Append a human-readable change note to the exchange comment field."""
    # TODO: potentially generate an exchange report with this
    try:
        original = float(original_amount)
        updated = float(exchange.get("amount", original_amount))
    except (TypeError, ValueError):
        return

    change = updated - original

    sign = "+" if change > 0 else "-"
    abs_change = abs(change)
    formatted_change = f"{abs_change:.3e}" if abs_change < 0.001 else f"{abs_change:.6g}"
    unit = exchange.get("unit", "")
    comment_line = (
        f"Applying the parameter \"{parameter_name}\" changed this flow "
        f"by {sign}{formatted_change} {unit}."
    )

    existing_comment = exchange.get("comment", "")
    if existing_comment is None:
        existing_comment = ""
    existing_comment = str(existing_comment)

    if existing_comment and not existing_comment.endswith("\n"):
        existing_comment += "\n"

    exchange["comment"] = f"{existing_comment}{comment_line}\n"


def _apply_parameter_handlers(
    activity: dict,
    exchange: dict,
    activities: list,
    parameter_name: str,
    parameter_value,
    parameter_default_value,
    bg_db: str,
) -> None:
    """
    Apply the parameter to the exchange using the appropriate handler function.
    The handler modifies the activity and exchange in place.
    PARAMETER_HANDLERS is a dictionary mapping parameter names to functions, defined in handlers.py.

    Args:
        activity (Dict): The activity dictionary (modified in place).
        exchange (Dict): The exchange dictionary (modified in place).
        parameter_name (str): The name of the parameter to apply.
        parameter_value (float): The value of the parameter to apply.
        activities (List[Dict]): The full list of activity dictionaries.
        parameter_default_value (float): The default value of the parameter from Excel.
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
    )
    _append_parameter_change_comment(exchange, parameter_name, original_amount)

    

def apply_parameters(activities: List[Dict], parameter_values: Dict[str, Any], bg_db: str) -> List[Dict]:
    """
    Apply parameter mapping to activities based on parameter_mapping.yml file.
    Modifies the activities in place and returns them.

    Args:
        activities (List[Dict]): List of activity dictionaries.
        parameter_values (Dict[str, Any]): Dictionary of parameter values from Excel.
        bg_db (str): Background database name.
    Returns:
        List[Dict]: Modified list of activity dictionaries.
    """
    print("Applying parameters to activities...")

    mapping = load_yaml(MAPPING_FILE)
    stage_aliases = _load_stage_aliases()
    material_aliases = _load_material_aliases()
    parameter_applied = 0
    exchange_modifications = 0
    
    # Iterate through each parameter
    for parameter_name, parameter_data in mapping.get("parameters", {}).items():
        # Skip if parameter has no value or is 0
        param_value, param_default_value = _parse_parameter_entry(parameter_values.get(parameter_name))
        if param_value is None or param_value == 0:
            continue

        parameter_applied += 1
        
        # Take snapshot of all activity exchanges at the START of this parameter
        # This ensures the parameter only processes exchanges that existed before it started
        activity_exchanges_snapshot = {}
        for act_idx, act in enumerate(activities):
            activity_exchanges_snapshot[act_idx] = list(act.get("exchanges", []))
        
        # Track exchanges already modified for this parameter to avoid duplicate modifications
        modified_exchanges = set()
        
        # Get all flows this parameter applies to
        flows = parameter_data.get("flows", [])
        
        # For each flow specification, find matching exchanges
        for flow_spec in flows:
            # Handle both single 'material' and multiple 'materials'
            material_names = flow_spec.get("materials", [])
            if not material_names:
                material_value = flow_spec.get("material")
                if material_value:
                    material_names = material_value if isinstance(material_value, list) else [material_value]
            
            # Handle both single 'stage' and multiple 'stages'
            stage_names = flow_spec.get("stages", [])
            if not stage_names:
                stage_value = flow_spec.get("stage")
                if stage_value:
                    # If stage is already a list, use it directly; otherwise wrap it
                    stage_names = stage_value if isinstance(stage_value, list) else [stage_value]
            
            flow_targets = _extract_flow_targets(flow_spec)
            
            # Iterate through each material
            for material_name in material_names:
                # Iterate through each stage
                for stage_name in stage_names:
                    # Iterate through each flow target tuple
                    for flow_type, flow_name in flow_targets:
                        flow_name = flow_name.lower()
                        
                        # Iterate through activities to find matches
                        for activity_idx, activity in enumerate(activities):
                            activity_name = activity.get("name", "")
                            
                            # Check if material and stage match
                            if not _matches_material(activity_name, material_name, material_aliases):
                                continue
                            if not _matches_stage(activity_name, stage_name, stage_aliases):
                                continue
                        
                            # Use the snapshot taken at parameter start
                            exchanges_snapshot = activity_exchanges_snapshot[activity_idx]
                            
                            # Check exchanges in this activity
                            for exchange_idx, exchange in enumerate(exchanges_snapshot):
                                exchange_name = exchange.get("name", "").lower()
                                exchange_type = exchange.get("type", "")
                                
                                # Skip if already modified for this parameter
                                exchange_key = (activity_idx, exchange_idx)
                                if exchange_key in modified_exchanges:
                                    continue

                                # Skip if exchange type does not match the flow specification
                                if flow_type is not None and exchange_type != flow_type:
                                    continue
                                
                                # Check if flow name matches exchange
                                if _matches_flow(exchange_name, flow_name):
                                    # Apply parameter to this exchange (modifies in place)
                                    _apply_parameter_handlers(activity,
                                                             exchange,
                                                             activities,
                                                             parameter_name,
                                                             param_value,
                                                             param_default_value,
                                                             bg_db)
                                    modified_exchanges.add(exchange_key)
                                    exchange_modifications += 1
    
    print(f"Applied {parameter_applied} parameters with {exchange_modifications} modifications made.")
    return activities