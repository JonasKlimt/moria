"""Map parameters and activity exchanges and modify exchange amount using parameter values."""

import yaml
from pathlib import Path
from typing import Dict, List

from .handlers import PARAMETER_HANDLERS

CONFIG_DIR = Path(__file__).parent.parent / "config"
MAPPING_FILE = CONFIG_DIR / "parameter_mapping.yml"
STAGE_ALIASES = CONFIG_DIR / "stage_aliases_mapping.yml"


def load_yaml(filepath: str) -> Dict:
    """Load parameter-flow mapping from YAML"""
    with open(filepath, 'r') as f:
        return yaml.safe_load(f)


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


def apply_parameter_handlers(activity, exchange, parameter_name, parameter_value): 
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
    
    # Iterate through each activity
    for activity in activities:
        activity_name = activity.get("name", "")
        
        # Check each exchange in the activity
        for exchange in activity.get("exchanges", []):
            exchange_name = exchange.get("name", "").lower()
            
            # Check if material name is in activity name
            for material in mapping.get("raw materials", []):
                material_name = material.get("name", "")
                
                # Skip if material name is not "all" or not in activity name
                if not matches_material(activity_name, material_name):
                    continue
                
                # Check if the stage aliases are in the acitivity name
                for stage in material.get("stages", []):
                    stage_name = stage.get("name", "")
                    
                    # Skip if stage alias is not "all" or not in activity name
                    if not matches_stage(activity_name, stage_name, stage_aliases):
                        continue
                    
                    # Check if exchange name matches any flow to parameter mapping
                    for flow in stage.get("flows", []):
                        flow_name = flow.get("name", "").lower()
                        
                        # Check if flow name is in the exchange name
                        if flow_name in exchange_name:
                            # Get parameter names that apply to this flow/exchange
                            parameters = flow.get("parameters", [])

                            # Get values for these parameters
                            for param in parameters:
                                param_value = parameter_values.get(param, None)

                                # Modify exchange amount
                                if param_value is not None:
                                    exchange["amount"] = apply_parameter_handlers(activity, exchange, param, param_value)
                                    modifications += 1
                                    break  # Move to next exchange
    
    print(f"Modified {modifications} exchanges")
    return activities