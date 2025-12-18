"""Map parameters and activity exchanges and modify exchange amount using parameter values."""

import yaml
from pathlib import Path
from typing import Dict, List

from .handlers import PARAMETER_HANDLERS
from ..utils.load_utils import load_yaml

CONFIG_DIR = Path(__file__).parent.parent / "config"
MAPPING_FILE = CONFIG_DIR / "parameter_mapping.yml"
STAGE_ALIASES = CONFIG_DIR / "stage_aliases_mapping.yml"


def load_stage_aliases() -> Dict[str, List[str]]:
    """Load stage aliases from YAML"""
    data = load_yaml(STAGE_ALIASES)
    return data.get("stage_aliases", {})


def matches_material(activity_name: str, material_name: str) -> bool:
    """Return True if the activity name contains the material name or if "all" materials are matched."""
    return material_name.lower() == "all" or material_name.lower() in activity_name.lower()


def matches_stage(activity_name: str, stage_name: str, aliases: Dict[str, List[str]]) -> bool:
    """Return True if the activity name contains any alias for the given stage."""
    stage_aliases = aliases.get(stage_name.lower(), [])

    return stage_name.lower() == "all" or any(alias in activity_name for alias in stage_aliases)


def apply_parameter_handlers(activity, exchange, parameter_name, parameter_value) -> float: 
    """
    Apply the parameter to the exchange using the appropriate handler function.
    PARAMETER_HANDLERS is a dictionary mapping parameter names to functions, defined in handlers.py.

    Args:
        activity (Dict): The activity dictionary.
        exchange (Dict): The exchange dictionary.
        parameter_name (str): The name of the parameter to apply.
        parameter_value (float): The value of the parameter to apply.
    Returns:
        handler function output (float): The modified exchange amount.
    """
    if parameter_name not in PARAMETER_HANDLERS:
        raise ValueError(f"No function defined for parameter: {parameter_name}")
    
    handler = PARAMETER_HANDLERS[parameter_name]

    return handler(activity, exchange, parameter_value)

    

def apply_parameters(activities: List[Dict], parameter_values: Dict[str, float]) -> List[Dict]:
    """
    Apply parameter mapping to activities based on parameter_mapping.yml file.
    Modifies the activities in place and returns them.

    Args:
        activities (List[Dict]): List of activity dictionaries.
        parameter_values (Dict[str, float]): Dictionary of parameter values from Excel.
    Returns:
        List[Dict]: Modified list of activity dictionaries.
    """
    mapping = load_yaml(MAPPING_FILE)
    stage_aliases = load_stage_aliases()
    modifications = 0
    
    # Iterate through each parameter
    for parameter_name, parameter_data in mapping.get("parameters", {}).items():
        # Skip if parameter has no value
        param_value = parameter_values.get(parameter_name)
        if param_value is None:
            continue
        
        # Get all flows this parameter applies to
        flows = parameter_data.get("flows", [])
        
        # For each flow specification, find matching exchanges
        for flow_spec in flows:
            material_name = flow_spec.get("material", "")
            stage_name = flow_spec.get("stage", "")
            
            # Handle both single 'name' and multiple 'names'
            flow_names = flow_spec.get("names", [])
            if not flow_names and flow_spec.get("name"):
                flow_names = [flow_spec.get("name")]
            
            # Iterate through each flow name
            for flow_name in flow_names:
                flow_name = flow_name.lower()
                
                # Iterate through activities to find matches
                for activity in activities:
                    activity_name = activity.get("name", "")
                    
                    # Check if material and stage match
                    if not matches_material(activity_name, material_name):
                        continue
                    if not matches_stage(activity_name, stage_name, stage_aliases):
                        continue
                    
                    # Check exchanges in this activity
                    for exchange in activity.get("exchanges", []):
                        exchange_name = exchange.get("name", "").lower()
                        
                        # Check if flow name matches exchange
                        if flow_name in exchange_name:
                            # Apply parameter to this exchange
                            exchange["amount"] = apply_parameter_handlers(
                                activity, exchange, parameter_name, param_value
                            )
                            modifications += 1
    
    print(f"Modified {modifications} exchanges")
    return activities