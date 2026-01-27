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

from ..utils.db_modification_utils import (
    add_exchange_to_activity,
    add_exchange_from_background
)
from ..utils.energy_conversion_utils import convert_energy
from ..utils.reductant_conversion_utils import convert_reductant
from ..utils.renewables_utils import (
    renewable_energy_production,
    battery_capacity_required,
    adjust_battery_exchange_amount,
)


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
    (...)
    Args:
        parameter_value (float): Fractional reduction in energy use (e.g., 0.2 for 20% reduction)
    """
    if exchange.get("type") != "technosphere": # TODO: should this be specified in the parameter_mapping.yml?
        return
    
    exchange["amount"] = exchange.get("amount", 0) * (1 - parameter_value)


@register_handler("material efficiency")
def apply_material_efficiency(activity, exchange, activities, parameter_value, bg_db) -> None:
    """
    (...)
    Args:
        parameter_value (float): Fractional reduction in material use (e.g., 0.2 for 20% reduction)
    """
    if exchange.get("type") != "technosphere":
        return
    
    exchange["amount"] = exchange.get("amount", 0) * (1 - parameter_value)


@register_handler("water circularity")
def apply_water_circularity(activity, exchange, activities, parameter_value, bg_db) -> None:
    """
    (...)
    Args:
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
    Reduces diesel consumption and adds equivalent in electricity, based on 
    Balboa-Espinoza, Victor, Juliana Segura-Salazar, Carlos Hunt, Douglas Aitken, and Levi Campos.
    “Comparative Life Cycle Assessment of Battery-Electric and Diesel Underground Mining Trucks.”
    Journal of Cleaner Production 425 (November 2023): 139056. https://doi.org/10.1016/j.jclepro.2023.139056.

    (...)
    Args:
        parameter_value (float): Fraction of diesel to be replaced by electricity (e.g., 0.3 for 30% replacement)
    """
    if exchange.get("type") != "technosphere":
        return
    
    # Calculate new exchange value for diesel
    original_diesel_amount = exchange.get("amount", 0)
    adjusted_diesel = original_diesel_amount * (1 - parameter_value)
    exchange["amount"] = adjusted_diesel
    
    # Amount of diesel being replaced
    diesel_energy = original_diesel_amount * parameter_value
    # Convert diesel to liters if necesasary
    if exchange.get("unit") is not "liter": 
        diesel_energy_liter = convert_energy( 
            source_carrier="diesel",
            source_unit=exchange.get("unit"),
            source_amount=diesel_energy,
            target_carrier="diesel",
            target_unit="liter"
        )

    # Calculate electricity needed to replace diesel based on: Balboa-Espinoza, et al. (2023)
    # 72 kWh/eff.h. of operation for electric truck vs 50 L/eff.h. of diesel truck
    electricity_additional = diesel_energy_liter * 72/50
    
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
        add_exchange_from_background(
            bg_db=bg_db,
            activity=activity,
            exchange=exchange,
            product_names="electricity, high voltage",
            amount=electricity_additional,
        )

    # Add battery electric truck (as proxy) if dataset exists in background database and building machine was used in buring diesel exchange
    if "building machine" in exchange.get("name", "").lower():
        try: # only available in premise
            add_exchange_from_background(
                bg_db=bg_db,
                activity=activity,
                exchange=exchange,
                product_names="heavy duty truck, battery electric, 60t gross weight, long haul",
                amount= 1.34e-7 * 72/50 # from ecoinvent 3.12 building machine dataset per liter of diesel, adjusted for electricity use
            )
        except ValueError:
            # Continue if battery electric truck exchange cannot be added
            pass


@register_handler("on-site renewable energy")
def apply_on_site_renewable_energy(activity, exchange, activities, parameter_value, bg_db) -> None:
    """
    Reduces grid electricity consumption by on-site renewable generation.
    Renewable energy is assumed to be 50% solar and 50% wind.
    Energy is stored in batteries, preferring LFP over NMC chemistries.
    Battery capacity is calculated based on electricity consumption.

    (...)
    Args:
        parameter_value (float): Fraction of grid electricity to be replaced by on-site renewables (e.g., 0.3 for 30% replacement)

    """
    if exchange.get("type") != "technosphere":
        return
    
    original_amount = exchange.get("amount", 0)
    exchange["amount"] = original_amount * (1 - parameter_value)
    adjusted_amount = original_amount * parameter_value

    # Calculate renewable energy production required
    renewable_energy_required = renewable_energy_production(
        electricity_consumed_kwh=adjusted_amount
    )
    # Add renewable energy production as a new exchange, 50% solar, 50% wind
    add_exchange_from_background(
        bg_db=bg_db,
        activity=activity,
        exchange=exchange,
        producer_names="electricity production, photovoltaic, 570kWp", # Add proper activity
        amount=renewable_energy_required/2, 
    )
    add_exchange_from_background(
        bg_db=bg_db,
        activity=activity,
        exchange=exchange,
        producer_names="electricity production, wind, 1-3MW turbine, onshore",
        amount=renewable_energy_required/2,
    )

    # Calculate battery capacity required
    battery_capacity = battery_capacity_required(
        electricity_consumed_kwh=adjusted_amount
    )
    # Add battery storage as a new exchange
    battery_exchange = add_exchange_from_background(
        bg_db=bg_db,
        activity=activity,
        exchange=exchange,
        producer_names=[ # from premise
                       "battery capacity, Li-ion, LFP, stationary",
                       "battery capacity, Li-ion, NMC955, stationary",
                       "battery capacity, Li-ion, NMC811, stationary",
                       # from ecoinvent
                       "battery cell, Li-ion, LFP",
                       "battery cell, Li-ion, NMC811",
                       ],
        amount=battery_capacity,
    )

    # Adjust only if the newly added battery exchange uses kilograms
    if battery_exchange and battery_exchange.get("unit") == "kilogram":
        adjust_battery_exchange_amount(battery_exchange, battery_capacity)


@register_handler("electrification of equipment")
def apply_electrification_of_equipment(activity, exchange, activities, parameter_value, bg_db) -> None:
    """
    Reduces diesel consumption for equipment in purification and refining stages
    and adds equivalent in electricity.
    Based on: Balboa-Espinoza, Victor, Juliana Segura-Salazar, Carlos Hunt, Douglas Aitken, and Levi Campos.
    “Comparative Life Cycle Assessment of Battery-Electric and Diesel Underground Mining Trucks.”
    Journal of Cleaner Production 425 (November 2023): 139056. https://doi.org/10.1016/j.jclepro.2023.139056.

    (...)
    Args:
        parameter_value (float): Fraction of diesel to be replaced by electricity (e.g., 0.3 for 30% replacement)
    """
    if exchange.get("type") != "technosphere":
        return
    
    # Calculate new exchange value for diesel
    original_diesel_amount = exchange.get("amount", 0)
    adjusted_diesel = original_diesel_amount * (1 - parameter_value)
    exchange["amount"] = adjusted_diesel
    
    # Amount of diesel being replaced
    diesel_energy = original_diesel_amount * parameter_value
    # Convert diesel to liters if necesasary
    if exchange.get("unit") is not "liter": 
        diesel_energy_liter = convert_energy( 
            source_carrier="diesel",
            source_unit=exchange.get("unit"),
            source_amount=diesel_energy,
            target_carrier="diesel",
            target_unit="liter"
        )

    # Calculate electricity needed to replace diesel based on: Balboa-Espinoza, et al. (2023)
    # 72 kWh/eff.h. of operation for electric truck vs 50 L/eff.h. of diesel truck
    electricity_additional = diesel_energy_liter * 72/50
    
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
        add_exchange_from_background(
            bg_db=bg_db,
            activity=activity,
            exchange=exchange,
            product_names="electricity, high voltage",
            amount=electricity_additional,
        )

    # Add battery electric truck (as proxy) if dataset exists in background database and building machine was used in buring diesel exchange
    if "building machine" in exchange.get("name", "").lower():
        try: # only available in premise
            add_exchange_from_background(
                bg_db=bg_db,
                activity=activity,
                exchange=exchange,
                product_names="heavy duty truck, battery electric, 60t gross weight, long haul",
                amount= 1.34e-7 * 72/50 # from ecoinvent 3.12 building machine dataset per liter of diesel, adjusted for electricity use
            )
        except ValueError:
            # Continue if battery electric truck exchange cannot be added
            pass


@register_handler("bioleaching")
def apply_bioleaching(activity, exchange, activities, parameter_value, bg_db) -> None:
    """
    Applies bioleaching parameter to an activity by adding a bioleaching exchange.

    (...)
    Args:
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

    (...)
    Args:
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
        source_reductant="coke",
        source_unit="kilogram",
        source_amount=alternative_amount,
        target_reductant="hydrogen",
        target_unit="kilogram"
    )

    # Add market hydrogen from the background database, preferring location matches and markets
    add_exchange_from_background(
        bg_db=bg_db,
        activity=activity,
        exchange=exchange,
        product_names="hydrogen, gaseous, low pressure",
        amount=hydrogen_amount,
    )


    