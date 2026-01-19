"""
Parameter handler functions to modify activity exchanges based on parameter values.
Each function corresponds to a specific parameter and implements the logic to adjust
the exchange amount accordingly.

    The following arguments are passed to each handler function:
    Args:
        activity (Dict): The activity to modify.
        exchange (Dict): The exchange being processed.
        activities (List[Dict]): The complete database in wurst format.
        parameter_value (float): The parameter value to apply.
        bg_db (str): Background database name.
    Returns:
        None: The function modifies the exchange in place.
    
    The parameter_value is described in each function's docstring.
    Other arguments are standard for all handler functions.
"""

import wurst as ws

from ..utils.db_modification_utils import (
    add_exchange_to_activity,
    add_market_exchange_from_background,
    create_technosphere_exchange,
)
from ..utils.energy_conversion_utils import convert_energy
from ..utils.reductant_conversion_utils import convert_reductant

# Dictionary to hold all parameter handlers, i.e., parameter names mapped to their functions
PARAMETER_HANDLERS = {}

# Decorator to register a parameter handler function. This adds the function to the PARAMETER_HANDLERS dictionary.
def register_handler(parameter) -> 'function':
    def decorator(func):
        PARAMETER_HANDLERS[parameter] = func
        return func
    return decorator


@register_handler("energy efficiency")
def apply_energy_efficiency(activity, exchange, activities, parameter_value, bg_db) -> None:
    """
    Args: (...)
        parameter_value (float): Fractional reduction in energy use (e.g., 0.2 for 20% reduction)
    """
    if exchange.get("type") != "technosphere": # TODO: should this be specified in the parameter_mapping.yml?
        return
    
    original_amount = exchange.get("amount", 0)
    adjusted_amount = original_amount * (1 - parameter_value)
    exchange["amount"] = adjusted_amount


@register_handler("material efficiency")
def apply_material_efficiency(activity, exchange, activities, parameter_value, bg_db) -> None:
    """
    Args: (...)
        parameter_value (float): Fractional reduction in material use (e.g., 0.2 for 20% reduction)
    """
    if exchange.get("type") != "technosphere":
        return
    
    original_amount = exchange.get("amount", 0)
    adjusted_amount = original_amount * (1 - parameter_value)
    exchange["amount"] = adjusted_amount


@register_handler("water circularity")
def apply_water_circularity(activity, exchange, activities, parameter_value, bg_db) -> None:
    """
    Args: (...)
        parameter_value (float): Fractional reduction in water use (e.g., 0.2 for 20% reduction)
    """
    if exchange.get("type") != "biosphere":
        return
    
    original_amount = exchange.get("amount", 0)
    # Check if the exchange is an input of water (positive amount)
    if parameter_value > 0:
        adjusted_amount = original_amount * (1 - parameter_value)
        exchange["amount"] = adjusted_amount


@register_handler("mine electrification")
def apply_mine_electrification(activity, exchange, activities, parameter_value, bg_db) -> None:
    """
    Reduces diesel consumption and adds equivalent in electricity.

    Args: (...)
        parameter_value (float): Fraction of diesel to be replaced by electricity (e.g., 0.3 for 30% replacement)
    """
    if exchange.get("type") != "technosphere":
        return
    
    # Calculate new exchange value for diesel
    original_diesel_amount = exchange.get("amount", 0)
    adjusted_diesel = original_diesel_amount * (1 - parameter_value)
    exchange["amount"] = adjusted_diesel
    
    # Calculate electricity needed to replace diesel
    diesel_energy = original_diesel_amount * parameter_value  # Amount of diesel being replaced
    electricity_additional = convert_energy(
        source_carrier="diesel",
        source_unit="liter",
        source_amount=diesel_energy,
        target_carrier="electricity",
        target_unit="kilowatt hour"
    )
    
    # Find existing electricity exchange (prefer high voltage over medium voltage)
    exchanges = activity.get("exchanges", [])
    electricity_exchange = None
    # Prefer high voltage
    for exch in exchanges:
        if (exch.get("type") == "technosphere" and 
            "high voltage" in exch.get("name", "").lower()):
            electricity_exchange = exch
            break
    # Fallback to medium voltage
    if not electricity_exchange:
        for exch in exchanges:
            if (exch.get("type") == "technosphere" and 
                "medium voltage" in exch.get("name", "").lower()):
                electricity_exchange = exch
                break
    
    if electricity_exchange:
        # Add to existing electricity exchange
        electricity_exchange["amount"] = electricity_exchange.get("amount", 0) + electricity_additional
    else:
        # Create a new high voltage electricity exchange
        create_technosphere_exchange(
            activity=activity,
            name="market for electricity, high voltage",
            product="electricity, high voltage",
            amount=electricity_additional,
            location=exchange.get("location", "GLO"),
            unit="kilowatt hour"
        )


@register_handler("bioleaching")
def apply_bioleaching(activity, exchange, activities, parameter_value, bg_db) -> None:
    """
    Applies bioleaching parameter to an activity by adding a bioleaching exchange.

    Args: (...)
        parameter_value (float): The bioleaching parameter value (fraction of tailings treated).
    """
    if exchange.get("type") != "technosphere":
        return
    
    # TODO: Calculate amount of bioleaching
    amount = parameter_value

    

    # Add the bioleaching exchange to the activity
    # TODO: Update producer activity name to match actual inventory
    add_exchange_to_activity(
        database=activities,
        activity=activity,
        producer_activity_name="test activity",
        producer_reference_product="test product",
        producer_location="GLO",
        amount=amount
    )


@register_handler("reductant substitution")
def apply_reductant_substitution(activity, exchange, activities, parameter_value, bg_db) -> None:
    """
    Substitutes a fraction of the reductant with an alternative reductant.
    TODO: account for coal represented in weight or energy units.

    Args: (...)
        parameter_value (float): Fraction of reductant to substitute (e.g., 0.3 for 30% substitution).
    """
    if exchange.get("type") != "technosphere":
        return
    
    original_amount = exchange.get("amount", 0)
    adjusted_amount = original_amount * (1 - parameter_value)
    exchange["amount"] = adjusted_amount
    
    # Calculate amount of alternative reductant to add
    alternative_amount = original_amount * parameter_value
    hydrogen_amount = convert_reductant(
        source_reductant="coal", #TODO: switch to coke if necessary
        source_unit="kilogram",
        source_amount=alternative_amount,
        target_reductant="hydrogen",
        target_unit="kilogram"
    )

    # Add market hydrogen from the background database, preferring location matches and markets
    add_market_exchange_from_background(
        bg_db=bg_db,
        activity=activity,
        exchange=exchange,
        product_name="hydrogen, gaseous, low pressure",
        amount=hydrogen_amount,
    )


    