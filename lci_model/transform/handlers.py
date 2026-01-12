"""
Parameter handler functions to modify activity exchanges based on parameter values.
Each function corresponds to a specific parameter and implements the logic to adjust
the exchange amount accordingly.
"""

from ..utils.db_modification_utils import add_exchange_to_activity

# Dictionary to hold all parameter handlers, i.e., parameter names mapped to their functions
PARAMETER_HANDLERS = {}

# Decorator to register a parameter handler function. This adds the function to the PARAMETER_HANDLERS dictionary.
def register_handler(parameter) -> 'function':
    def decorator(func):
        PARAMETER_HANDLERS[parameter] = func
        return func
    return decorator


@register_handler("energy efficiency")
def apply_energy_efficiency(activity, exchange, parameter_value, activities) -> None:
    if exchange.get("type") != "technosphere": # TODO: should this be specified in the parameter_mapping.yml?
        return
    
    original_amount = exchange.get("amount", 0)
    adjusted_amount = original_amount * (1 - parameter_value)
    exchange["amount"] = adjusted_amount


@register_handler("material efficiency")
def apply_material_efficiency(activity, exchange, parameter_value, activities) -> None:
    if exchange.get("type") != "technosphere":
        return
    
    original_amount = exchange.get("amount", 0)
    adjusted_amount = original_amount * (1 - parameter_value)
    exchange["amount"] = adjusted_amount


@register_handler("water circularity")
def apply_water_circularity(activity, exchange, parameter_value, activities) -> None:
    if exchange.get("type") != "biosphere":
        return
    
    original_amount = exchange.get("amount", 0)
    # Check if the exchange is an input of water (positive amount)
    if parameter_value > 0:
        adjusted_amount = original_amount * (1 - parameter_value)
        exchange["amount"] = adjusted_amount


@register_handler("mine electrification")
def apply_mine_electrification(activity, exchange, parameter_value, activities) -> None:
    """
    Replace diesel with electricity based on parameter_value (electrification fraction).
    Reduces diesel consumption and adds equivalent electricity, accounting for efficiency gains.
    """

    # TODO: get as much as possible to utils

    if exchange.get("type") != "technosphere":
        return
    
    original_diesel_amount = exchange.get("amount", 0)
    
    # Reduce diesel by the electrification fraction
    adjusted_diesel = original_diesel_amount * (1 - parameter_value)
    exchange["amount"] = adjusted_diesel
    
    # Calculate electricity needed to replace diesel
    # Assuming diesel has ~10 kWh/liter energy content
    # and maybe #TODO electric equipment is ~2.5x more efficient than diesel
    diesel_energy = original_diesel_amount * parameter_value  # Amount of diesel being replaced
    electricity_needed = diesel_energy * 10 # / 2.5  # Convert to kWh with efficiency factor
    
    # Find or create electricity exchange in the activity
    electricity_exchange = None
    for exch in activity.get("exchanges", []):
        exch_name = exch.get("name", "").lower()
        if "electricity" in exch_name and exch.get("type") == "technosphere":
            electricity_exchange = exch # TODO: handle multiple electricity exchanges: choose high > medium > low voltage
            break
    
    if electricity_exchange:
        # Add to existing electricity exchange
        electricity_exchange["amount"] = electricity_exchange.get("amount", 0) + electricity_needed
    else:
        # Create a new electricity exchange
        new_exchange = {
            "name": "market for electricity, high voltage",
            "reference product": "electricity, high voltage",
            "location": exchange.get("location", "GLO"),  # Use same location as the diesel exchange
            "amount": electricity_needed,
            "unit": "kilowatt hour",
            "database": exchange.get("database"),  # Use same database as the diesel exchange
            "type": "technosphere",
        }
        activity.setdefault("exchanges", []).append(new_exchange)


#TODO: creat inventory for import and add to dataset
@register_handler("bioleaching")
def apply_bioleaching(activity, exchange, parameter_value, activities) -> None:
    """
    Apply bioleaching parameter to an activity by adding a bioleaching exchange.
    
    Args:
        activity (Dict): The activity to modify.
        exchange (Dict): The exchange being processed.
        parameter_value (float): The bioleaching parameter value (fraction of material treated).
        activities (List[Dict]): The complete database in wurst format.
    """
    if exchange.get("type") != "technosphere":
        return
    
    # TODO: Calculate amount of bioleaching
    
    # Add the bioleaching exchange to the activity
    # TODO: Update producer activity name to match actual inventory
    add_exchange_to_activity(
        database=activities,
        activity=activity,
        producer_activity_name="test activity",
        amount=parameter_value,
        location="GLO" # TODO ´: handle specific location if needed
    )