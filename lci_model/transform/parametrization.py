"""Map parameters and activity exchanges and modify exchange amount using parameter values."""

from pathlib import Path
from typing import Any, Dict, List, Tuple

from .handlers import PARAMETER_HANDLERS
from ..utils.load_utils import load_yaml

CONFIG_DIR = Path(__file__).parent.parent / "config"
MAPPING_FILE = CONFIG_DIR / "parameter_mapping.yml"
STAGE_ALIASES = CONFIG_DIR / "stage_aliases_mapping.yml"


def _load_stage_aliases() -> Dict[str, List[str]]:
    """Load stage aliases from YAML"""
    data = load_yaml(STAGE_ALIASES)
    return data.get("stage_aliases", {})


def _matches_material(activity_name: str, material_name: str) -> bool:
    """Return True if the activity name contains the material name or if "all" materials are matched."""
    return material_name.lower() == "all" or material_name.lower() in activity_name.lower()
    # TODO: there can also be e.g., copper in the dataset name but it does not relate to copper, or another product of copper is in the name but is not named "copper"
    # Maybe ther shoud be another mapping file similar to stage_aliases_ampping.yml for the materials, e.g., listing all products and intermediate products

def _matches_stage(activity_name: str, stage_name: str, aliases: Dict[str, List[str]]) -> bool:
    """Return True if the activity name contains any alias for the given stage."""
    stage_aliases = aliases.get(stage_name.lower(), [])
    return stage_name.lower() == "all" or any(alias in activity_name for alias in stage_aliases)

def _matches_flow(exchange_name: str, flow_name: str) -> bool:
    """Return True if the exchange name contains the flow name or if "all" flows are matched."""
    return flow_name.lower() == "all" or flow_name.lower() in exchange_name.lower()


def _parse_parameter_entry(parameter_entry: Any) -> Tuple[Any, Any]:
    """Return (scenario_value, default_value) from a parameter entry."""
    if isinstance(parameter_entry, dict):
        return parameter_entry.get("value"), parameter_entry.get("default")
    return parameter_entry, None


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
    
    handler = PARAMETER_HANDLERS[parameter_name]
    handler(
        activity,
        exchange,
        activities,
        parameter_value,
        bg_db,
        parameter_default_value=parameter_default_value,
    )

    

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
    modifications = 0
    
    # Iterate through each parameter
    for parameter_name, parameter_data in mapping.get("parameters", {}).items():
        # Skip if parameter has no value or is 0
        param_value, param_default_value = _parse_parameter_entry(parameter_values.get(parameter_name))
        if param_value is None or param_value == 0:
            continue
        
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
            
            # Handle both single 'name' and multiple 'names'
            flow_names = flow_spec.get("names", [])
            if not flow_names:
                name_value = flow_spec.get("name")
                if name_value:
                    # If name is already a list, use it directly; otherwise wrap it
                    flow_names = name_value if isinstance(name_value, list) else [name_value]
            
            # Iterate through each material
            for material_name in material_names:
                # Iterate through each stage
                for stage_name in stage_names:
                    # Iterate through each flow name
                    for flow_name in flow_names:
                        flow_name = flow_name.lower()
                        
                        # Iterate through activities to find matches
                        for activity_idx, activity in enumerate(activities):
                            activity_name = activity.get("name", "")
                            
                            # Check if material and stage match
                            if not _matches_material(activity_name, material_name):
                                continue
                            if not _matches_stage(activity_name, stage_name, stage_aliases):
                                continue
                        
                            # Use the snapshot taken at parameter start
                            exchanges_snapshot = activity_exchanges_snapshot[activity_idx]
                            
                            # Check exchanges in this activity
                            for exchange_idx, exchange in enumerate(exchanges_snapshot):
                                exchange_name = exchange.get("name", "").lower()
                                
                                # Skip if already modified for this parameter
                                exchange_key = (activity_idx, exchange_idx)
                                if exchange_key in modified_exchanges:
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
                                    modifications += 1
    
    print(f"Modified {modifications} exchanges") # TODO: what should this print say?
    return activities