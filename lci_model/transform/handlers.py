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

All references mentioned thoruhgout the script are listed in the documentation (see docs/source/references.rst).
Parameters are grouped according to the classification in Klimt et al. (2026).
"""

from pathlib import Path
from functools import lru_cache
import inspect

from lci_model.utils.direct_emissions_utils import reduce_environmental_exchanges
from ..utils.db_modification_utils import (
    add_exchange_to_activity,
    add_exchange_from_background,
    find_electricity_exchange,
    scale_exchange_amount,
)
from ..utils.energy_conversion_utils import convert_energy, infer_carrier_from_source_product
from ..utils.load_utils import load_yaml
from ..utils.ore_grade_utils import calculate_ore_grade_scaling


# Function to retrieve model variables from the YAML configuration file
@lru_cache(maxsize=None) # to reduce repeated file reads, we can cache the model variables loaded from the YAML file
def model_var(key: str) -> float | tuple[float, float]:
    """Return model baseline value for key as float or (a, b) tuple when baseline is a mapping."""
    model_variables_path = Path(__file__).resolve().parents[1] / "config" / "model_variables.yml"
    config = load_yaml(str(model_variables_path)) or {}
    model_variables = config.get("model", {})
    baseline = model_variables[key].get("baseline")

    if isinstance(baseline, dict):
        a = baseline.get("a")
        b = baseline.get("b")
        return float(a), float(b)
    
    return float(baseline)


# Dictionary to hold all parameter handlers, i.e., parameter names mapped to their functions
PARAMETER_HANDLERS = {}

# Decorator to register a parameter handler function. This adds the function to the PARAMETER_HANDLERS dictionary.
def register_handler(parameter) -> 'function':
    def decorator(func):
        accepts_default = "parameter_default_value" in inspect.signature(func).parameters
        accepts_parameter_name = "parameter_name" in inspect.signature(func).parameters

        def wrapper(
            activity,
            exchange,
            activities,
            parameter_value,
            bg_db,
            *,
            parameter_default_value=None,
            parameter_name,
        ):
            kwargs = {}
            if accepts_default:
                kwargs["parameter_default_value"] = parameter_default_value
            if accepts_parameter_name:
                kwargs["parameter_name"] = parameter_name
            return func(activity, exchange, activities, parameter_value, bg_db, **kwargs)

        PARAMETER_HANDLERS[parameter] = wrapper
        return func
    return decorator


############################################ Ore Grade ############################################

def _apply_ore_grade(exchange, parameter_value, parameter_default_value, ORE_GRADE_ENERGY_RELATION):
    """
    Scales exchanges based on ore grade energy relationship (energy = a * (ore grade ^ b)).
    Exchange inputs are multiplied with the relative change in energy demand based on the absolute
    change of ore grade.

    Args:
        parameter_value (float): Scenario ore grade value.
        parameter_default_value (float): Default ore grade value.
    """
    if exchange.get("type") == "production":
        return

    # Fetch ore grade to energy equation variables
    a, b = model_var(ORE_GRADE_ENERGY_RELATION)

    # Calculate exchange amount change based on ore grade change
    relative_change = calculate_ore_grade_scaling(a, b, parameter_value, parameter_default_value)
    scale_exchange_amount(exchange, relative_change)

def _register_ore_grade_handlers() -> None:
    """Register ore-grade handlers from relation-key mapping to avoid repetitive boilerplate."""
    relation_keys = {
        "ore grade copper": "COPPER_ORE_GRADE_ENERGY_RELATION",
        "ore grade nickel sulfide": "NICKEL_SULFIDES_ORE_GRADE_ENERGY_RELATION",
        "ore grade nickel laterite": "NICKEL_LATERITE_ORE_GRADE_ENERGY_RELATION",
        "ore grade lithium spodumene": "LITHIUM_SPODUMENE_ORE_GRADE_ENERGY_RELATION",
        "ore grade lead": "LEAD_ORE_GRADE_ENERGY_RELATION",
        "ore grade zinc": "ZINC_ORE_GRADE_ENERGY_RELATION",
        "ore grade gold": "GOLD_ORE_GRADE_ENERGY_RELATION",
        "ore grade manganese": "MANGANESE_ORE_GRADE_ENERGY_RELATION",
    }

    for parameter_name, relation_key in relation_keys.items():
        @register_handler(parameter_name)
        def _handler(activity, exchange,activities, parameter_value, bg_db, parameter_default_value=None, _relation_key=relation_key) -> None:
            _apply_ore_grade(exchange, parameter_value, parameter_default_value, _relation_key)


_register_ore_grade_handlers()


############################################ New Technology ############################################

@register_handler("mine electrification")
def apply_mine_electrification(activity, exchange, activities, parameter_value, bg_db, parameter_name: str) -> None:
    """
    Reduces diesel consumption and adds equivalent in electricity.

    (...)
    Args:
        parameter_value (float): Fraction of diesel to be replaced by electricity (e.g., 0.3 for 30% replacement)
    """
    # Calculate new exchange value for diesel
    original_diesel_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)

    # Amount of diesel being replaced
    diesel_energy = original_diesel_amount * parameter_value

    # If dataset in machine operation in hour is present, exchange it with its equivalent given as addtional LCI
    if exchange.get("unit") == "hour":
        add_exchange_to_activity(
            database=activities,
            activity=activity,
            producer_activity_name="usage, battery electric building machine, underground mining",
            producer_reference_product="battery electric building machine, underground mining",
            producer_location="GLO",
            amount=diesel_energy,
            parameter_name=parameter_name,
        )
        return

    # Convert diesel to liters if necesasary
    if exchange.get("unit") != "liter": 
        diesel_energy_liter = convert_energy( 
            source_carrier="diesel",
            source_unit=exchange.get("unit"),
            source_amount=diesel_energy,
            target_carrier="diesel",
            target_unit="liter"
        )
    else:
        diesel_energy_liter = diesel_energy
    # Calculate electricity needed to replace diesel
    electricity_additional = diesel_energy_liter * model_var("MINING_TRUCKS_DIESEL_TO_ELECTRICITY")
    
    # Find existing electricity exchange (prefer high voltage > medium voltage > low voltage)
    electricity_exchange = find_electricity_exchange(activity)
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
            parameter_name=parameter_name,
        )

    # Add battery electric building machine dataset as proxy from additional_inventories.xlsx
    if "building machine" in exchange.get("name", "").lower():
        add_exchange_to_activity(
            database=activities,
            activity=activity,
            producer_activity_name="usage, battery electric building machine",
            producer_reference_product="battery electric building machine",
            producer_location="GLO",
            amount=electricity_additional,
            parameter_name=parameter_name,
        )
    else:
        # Reduce biosphere exchanges (i.e., emissions) from diesel combustion
        reduce_environmental_exchanges(
            activity=activity,
            fuel="diesel",
            amount=diesel_energy,
            unit=exchange.get("unit"),
        )


@register_handler("electrification of equipment")
def apply_electrification_of_equipment(activity, exchange, activities, parameter_value, bg_db, parameter_name: str) -> None:
    """
    Reduces diesel consumption for equipment in purification and refining stages and adds equivalent in electricity.
    Mining truck diesel to electricity conversion factor is assumed to be similar for other equipment in the absence of specific data.

    (...)
    Args:
        parameter_value (float): Fraction of diesel to be replaced by electricity (e.g., 0.3 for 30% replacement)
    """
    # Calculate new exchange value for diesel
    original_diesel_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)
    
    # Amount of diesel being replaced
    diesel_energy = original_diesel_amount * parameter_value

    # If dataset in machine operation in hour is present, exchange it with its equivalent given as addtional LCI
    if exchange.get("unit") == "hour":
        add_exchange_to_activity(
            database=activities,
            activity=activity,
            producer_activity_name="usage, battery electric building machine, underground mining",
            producer_reference_product="battery electric building machine, underground mining",
            producer_location="GLO",
            amount=diesel_energy,
            parameter_name=parameter_name,
        )
        return

    # Convert diesel to liters if necesasary
    if exchange.get("unit") != "liter": 
        diesel_energy_liter = convert_energy( 
            source_carrier="diesel",
            source_unit=exchange.get("unit"),
            source_amount=diesel_energy,
            target_carrier="diesel",
            target_unit="liter"
        )
    else:
        diesel_energy_liter = diesel_energy
    # Calculate electricity needed to replace diesel
    electricity_additional = diesel_energy_liter * model_var("MINING_TRUCKS_DIESEL_TO_ELECTRICITY")
    
    # Find existing electricity exchange (prefer high voltage > medium voltage > low voltage)
    electricity_exchange = find_electricity_exchange(activity)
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
            parameter_name=parameter_name,
        )

    # Add battery electric building machine dataset as proxy from additional_inventories.xlsx
    if "building machine" in exchange.get("name", "").lower():
        add_exchange_to_activity(
            database=activities,
            activity=activity,
            producer_activity_name="usage, battery electric building machine",
            producer_reference_product="battery electric building machine",
            producer_location="GLO",
            amount=electricity_additional,
            parameter_name=parameter_name,
        )
    else:
        # Reduce biosphere exchanges (i.e., emissions) from diesel combustion
        reduce_environmental_exchanges(
            activity=activity,
            fuel="diesel",
            amount=diesel_energy,
            unit=exchange.get("unit"),
        )


@register_handler("low T heat electrification")
def apply_low_t_heat_electrification(activity, exchange, activities, parameter_value, bg_db, parameter_name: str) -> None:
    """
    Applies low T heat electrification parameter to an activity by replacing heat with electricity.
    This applies to fuel boilers being subsituted by electric boilers (99% efficiency) and furnace start-up or auxiliar heat processes
    powered by LPG/LFO substituted by electric resistance furnaces (99% efficiency) (Frauenhofer ISI, 2024).

    (...)
    Args:
        parameter_value (float): Fraction of heat to be replaced by electricity (e.g., 0.3 for 30% replacement)
    """
    # Calculate new exchange value for heat
    original_heat_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)

    source_product = infer_carrier_from_source_product(exchange.get("name", ""))
    
    # If the exchange is not presented in energy units (i.e., heat), calculate the heat energy by applying the fuel boiler efficiency
    heat_amount = original_heat_amount
    if "heat" not in exchange.get("name", "").lower():
        heat_amount = original_heat_amount * model_var("FUEL_HEAT_EFFICIENCY")

    # Calculate the amount of heat energy to be replaced by electricity
    heat_energy = (heat_amount * parameter_value) / model_var("ELECTRIC_HEAT_EFFICIENCY")

    # Convert heat to electricity
    electric_energy = convert_energy( 
        source_carrier=source_product,
        source_unit=exchange.get("unit"),
        source_amount=heat_energy,
        target_carrier="electricity",
        target_unit="kilowatt hour"
    )
    
    # Find existing electricity exchange (prefer high voltage > medium voltage > low voltage)
    electricity_exchange = find_electricity_exchange(activity)
    
    if electricity_exchange:
        # Add to existing electricity exchange
        electricity_exchange["amount"] = electricity_exchange.get("amount", 0) + electric_energy
    else:
        # Create a new high voltage electricity exchange
        add_exchange_from_background(
            bg_db=bg_db,
            activity=activity,
            exchange=exchange,
            product_names="electricity, high voltage",
            amount=electric_energy,
            parameter_name=parameter_name,
        )

    # Reduce biosphere exchanges (i.e., emissions) if heat source exchange is given in weight not energy units, and if the activity has biosphere exchanges to reduce
    if exchange.get("unit") == "kilogram" and activity.get("exchanges", []):
        reduce_environmental_exchanges(
            activity=activity,
            fuel=source_product,
            amount=heat_energy,
            unit=exchange.get("unit"),
        )

@register_handler("high T heat generation via H2")
def apply_high_t_heat_generation_via_h2(activity, exchange, activities, parameter_value, bg_db, parameter_name: str) -> None:
    """
    Applies high T heat generation via H2 parameter to an activity by replacing heat from fossil sources with heat from hydrogen.

    (...)
    Args:
        parameter_value (float): Fraction of heat to be replaced by hydrogen (e.g., 0.3 for 30% replacement)
    """
    # Calculate new exchange value for heat
    original_heat_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)

    # If the exchange unit is in energy
    if exchange.get("unit") == "megajoule": 
        try:
            # If premise is used as a bg db then an activity like the following will be available
            add_exchange_from_background(
                bg_db=bg_db,
                activity=activity,
                exchange=exchange,
                producer_names="heat production, from hydrogen",
                amount=original_heat_amount * parameter_value,
                parameter_name=parameter_name,
            )
        except ValueError: 
            # If no activity was found in the bg db, we add the exchange from additional imported inventories 
            add_exchange_to_activity(
                database=activities,
                activity=activity,
                producer_activity_name="heat production, from hydrogen-fired one gigawatt gas turbine",
                producer_reference_product="heat, district or industrial, hydrogen",
                producer_location="GLO",
                amount=original_heat_amount * parameter_value,
                parameter_name=parameter_name,
            )

    # If the exchange unit is in weight
    elif exchange.get("unit") == "kilogram" or exchange.get("unit") == "cubic meter": # TODO: maybe put smth like this into weight vs energy unit yaml?

        source_product = infer_carrier_from_source_product(exchange.get("name", ""))

        # Calculate the H2 equivalent
        hydrogen_equivalent = convert_energy(
            source_carrier=source_product,
            source_unit=exchange.get("unit"),
            source_amount=original_heat_amount * parameter_value,
            target_carrier="hydrogen",
            target_unit="kilogram"
        )
        # Add H2 as an exchange
        add_exchange_from_background(
            bg_db=bg_db,
            activity=activity,
            exchange=exchange,
            producer_names="hydrogen, gaseous, low pressure",
            amount=hydrogen_equivalent,
            parameter_name=parameter_name,
        )
        # Reduce envrionmental emissions from fossil fuel combustion
        reduce_environmental_exchanges(
            activity=activity,
            fuel=source_product,
            amount=original_heat_amount * parameter_value,
            unit=exchange.get("unit"),
        )


@register_handler("tailings bioleaching")
def apply_tailings_bioleaching(activity, exchange, activities, parameter_value, bg_db, parameter_name: str) -> None:
    """
    Applies bioleaching parameter to tailings management by substiuting current tailings management practices with bioleaching.
    This only applies to sulfidic tailings.

    (...)
    Args:
        parameter_value (float): The bioleaching parameter value (fraction of tailings treated).
    """
    # Adjust tailings amount
    original_tailings_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)

    # Calculate new tailings amount to be managed with bioleaching
    bioleached_tailings = original_tailings_amount * parameter_value

    # Add the bioleaching exchange to the activity
    add_exchange_to_activity(
        database=activities,
        activity=activity,
        producer_activity_name="treatment of sulfidic tailings, generic, bioleaching",
        producer_reference_product="sulfidic tailings, generic",
        producer_location="GLO",
        amount=bioleached_tailings,
        parameter_name=parameter_name,
    )


@register_handler("tailings backfilling")
def apply_tailings_backfilling(activity, exchange, activities, parameter_value, bg_db, parameter_name: str) -> None:
    """
    Applies tailings backfilling parameter to an activity by changing the tailings management practice
    from impoundment to backfilling. This only applies to sulfidic tailings.

    (...)
    Args:
        parameter_value (float): Fraction of tailings management pratices to be changed.
    """
    # Adjust tailings amount
    original_tailings_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)

    # Calculate new tailings amount to be managed with backfilling
    backfilled_tailings = original_tailings_amount * parameter_value

    # Add new tailings management exchange to the activity
    add_exchange_to_activity(
        database=activities,
        activity=activity,
        producer_activity_name="treatment of sulfidic tailings, generic, backfilling",
        producer_reference_product="sulfidic tailings, generic",
        producer_location="GLO",
        amount=backfilled_tailings,
        parameter_name=parameter_name,
    )


############################################ Process Efficiency ############################################

@register_handler("energy efficiency")
def apply_energy_efficiency(activity, exchange, activities, parameter_value, bg_db) -> None:
    """
    (...)
    Args:
        parameter_value (float): Fractional reduction in energy use (e.g., 0.2 for 20% reduction)
    """
    scale_exchange_amount(exchange, 1 - parameter_value)


@register_handler("material efficiency")
def apply_material_efficiency(activity, exchange, activities, parameter_value, bg_db) -> None:
    """
    (...)
    Args:
        parameter_value (float): Fractional reduction in material use (e.g., 0.2 for 20% reduction)
    """
    scale_exchange_amount(exchange, 1 - parameter_value)


@register_handler("recovery efficiency")
def apply_recovery_efficiency(activity, exchange, activities, parameter_value, bg_db) -> None:
    """
    (...)
    Args:
        parameter_value (float): Fractional increase in recovery efficiency (e.g., 0.2 for 20% increase), reduces input exchange amounts
    """
    scale_exchange_amount(exchange, 1 - parameter_value)


############################################ Material Inputs ############################################

@register_handler("biobased reductant")
def apply_biobased_reductant(activity, exchange, activities, parameter_value, bg_db, parameter_name: str) -> None:
    """
    Substitutes a fraction of the reductant with an alternative reductant.

    (...)
    Args:
        parameter_value (float): Fraction of reductant to substitute (e.g., 0.3 for 30% substitution).
    """
    # only considers exchanges in weight, i.e., exchanges in energy units (heat production) is ignored as it is assumed to not be used as a reductant
    if exchange.get("unit") != "kilogram":
        return
    
    original_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)
    
    # Calculate amount of alternative reductant to add
    alternative_amount = original_amount * parameter_value
    add_exchange_to_activity(
        database=activities,
        activity=activity,
        producer_activity_name="pelletized biocarbon production",
        producer_reference_product="pelletized biocarbon",
        producer_location="GLO",
        amount=alternative_amount,
        parameter_name=parameter_name,
    )


@register_handler("water circularity")
def apply_water_circularity(activity, exchange, activities, parameter_value, bg_db, parameter_name: str) -> None:
    """
    Applies water circularity parameter to an activity by reducing freshwater use and adding recovered water from slurry dewatering.

    Args:
        parameter_value (float): Fractional reduction in water use (e.g., 0.2 for 20% reduction)
    """
    # If the parameter value is above this threshold, the user should be warned that this may lead to underestimated energy requirements due to exponentially increasing energy requirements for increaseing water recovery.
    if parameter_value > 0.4:
        print(f"Warning: Water circularity parameter value of {parameter_value} is quite high. This may lead to underestimated energy requirements.")

    original_amount = exchange.get("amount", 0)

    # Check if the exchange is an input of water (positive amount)
    if parameter_value > 0:
        scale_exchange_amount(exchange, 1 - parameter_value)

    recirculated_amount = original_amount * parameter_value
    if recirculated_amount > 0:
        add_exchange_to_activity(
            database=activities,
            activity=activity,
            producer_activity_name="flotation and mechanical dewatering of slurry",
            producer_reference_product="water, recovered from slurry",
            producer_location="GLO",
            amount=recirculated_amount,
            parameter_name=parameter_name,
        )


############################################ Energy Inputs ############################################

@register_handler("on-site renewable energy")
def apply_on_site_renewable_energy(activity, exchange, activities, parameter_value, bg_db, parameter_name: str) -> None:
    """
    Reduces grid electricity consumption by on-site renewable generation.

    (...)
    Args:
        parameter_value (float): Fraction of grid electricity to be replaced by on-site renewables (e.g., 0.3 for 30% replacement)

    """
    original_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)
    adjusted_amount = original_amount * parameter_value

    add_exchange_to_activity(
        database=activities,
        activity=activity,
        producer_activity_name="electricity production, renewable energy system, on-site, with LFP battery storage",
        producer_reference_product="electricity, high voltage",
        producer_location="GLO",
        amount=adjusted_amount,
        parameter_name=parameter_name,
    )