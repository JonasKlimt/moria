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

    For Excel input, parameter_value of all non-ore-grade handlers is the difference between the
    scenario value and the default value (the inventories already embody the default), applied
    to the current exchange amount. Ore-grade handlers receive the absolute scenario value and
    the default and compute the relative change themselves.

Parameters are grouped according to the classification in Klimt et al. (2026).
"""

from pathlib import Path
from functools import lru_cache
import inspect
from typing import Any, Callable

from ..utils.direct_emissions_utils import reduce_environmental_exchanges
from ..utils.db_modification_utils import (
    add_exchange_from_background,
    add_exchange_from_background_or_additional,
    find_electricity_exchange,
    scale_exchange_amount,
)
from ..utils.energy_conversion_utils import convert_energy, infer_carrier_from_source_product
from ..utils.load_utils import load_yaml
from ..utils.ore_grade_utils import calculate_ore_grade_scaling


# Function to retrieve model variables from the YAML configuration file
# Cache model variables to avoid repeated reads from YAML.
@lru_cache(maxsize=None)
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

# Parameters whose handlers use the absolute scenario value and the default themselves
# (ore grade). All other parameters receive the delta between scenario value and default.
DEFAULT_BASED_PARAMETERS: set[str] = set()

# Track one-time warnings to avoid repeated log noise across multiple matching flows.
_water_circularity_warning_emitted = False

# Decorator to register a parameter handler in PARAMETER_HANDLERS.
def register_handler(parameter: str) -> Callable[[Callable[..., None]], Callable[..., None]]:
    def decorator(func: Callable[..., None]) -> Callable[..., None]:
        accepts_default = "parameter_default_value" in inspect.signature(func).parameters
        accepts_parameter_name = "parameter_name" in inspect.signature(func).parameters
        if accepts_default:
            DEFAULT_BASED_PARAMETERS.add(parameter)

        def wrapper(
            activity: dict[str, Any],
            exchange: dict[str, Any],
            activities: list[dict[str, Any]],
            parameter_value: float,
            bg_db: str,
            *,
            parameter_default_value: float | None = None,
            parameter_name: str,
        ) -> None:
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

def _apply_ore_grade(
    exchange: dict[str, Any],
    parameter_value: float,
    parameter_default_value: float | None,
    ore_grade_energy_relation: str,
) -> None:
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
    a, b = model_var(ore_grade_energy_relation)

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
        def _handler(
            activity: dict[str, Any],
            exchange: dict[str, Any],
            activities: list[dict[str, Any]],
            parameter_value: float,
            bg_db: str,
            parameter_default_value: float | None = None,
            _relation_key: str = relation_key,
        ) -> None:
            _apply_ore_grade(exchange, parameter_value, parameter_default_value, _relation_key)


_register_ore_grade_handlers()


######################################## New Technology ########################################

@register_handler("mine electrification")
def apply_mine_electrification(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str,
    parameter_name: str,
) -> None:
    """
    Reduces diesel consumption and adds equivalent in electricity.

    (...)
    Args:
        parameter_value (float): Fraction of diesel to replace with electricity
            (e.g., 0.3 for 30% replacement).

    """
    if exchange.get("unit") == "unit" or "kilometer" in exchange.get("unit"):
        return  # skip if exchange is not an energy exchange

    # Calculate new exchange value for diesel
    original_diesel_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)

    # Amount of diesel being replaced
    diesel_energy = original_diesel_amount * parameter_value

    # If a machine-operation dataset in hours is present, exchange it with
    # its equivalent from the additional LCI.
    if exchange.get("unit") == "hour":
        add_exchange_from_background_or_additional(
            bg_db=bg_db,
            activity=activity,
            exchange=exchange,
            activities=activities,
            amount=diesel_energy,
            parameter_name=parameter_name,
            product_name="battery electric building machine, underground mining",
            producer_name="usage, battery electric building machine, underground mining",
            location="GLO",
        )
        return

    # Convert diesel to liters if necessary.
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
        electricity_exchange["amount"] = (
            electricity_exchange.get("amount", 0) + electricity_additional
        )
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
        add_exchange_from_background_or_additional(
            bg_db=bg_db,
            activity=activity,
            exchange=exchange,
            activities=activities,
            amount=electricity_additional,
            parameter_name=parameter_name,
            product_name="battery electric building machine",
            producer_name="usage, battery electric building machine",
            location="GLO",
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
def apply_electrification_of_equipment(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str,
    parameter_name: str,
) -> None:
    """
    Reduces diesel consumption for equipment in purification/refining and
    adds equivalent electricity demand.

    Mining truck diesel-to-electricity conversion is used as proxy for other
    equipment in the absence of specific data.

    (...)
    Args:
        parameter_value (float): Fraction of diesel to replace with electricity
            (e.g., 0.3 for 30% replacement).
    """
    if exchange.get("unit") == "unit" or "kilometer" in exchange.get("unit"):
        return  # skip if exchange is not an energy exchange
    
    # Calculate new exchange value for diesel
    original_diesel_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)
    
    # Amount of diesel being replaced
    diesel_energy = original_diesel_amount * parameter_value

    # If a machine-operation dataset in hours is present, exchange it with
    # its equivalent from the additional LCI.
    if exchange.get("unit") == "hour":
        add_exchange_from_background_or_additional(
            bg_db=bg_db,
            activity=activity,
            exchange=exchange,
            activities=activities,
            amount=diesel_energy,
            parameter_name=parameter_name,
            product_name="battery electric building machine, underground mining",
            producer_name="usage, battery electric building machine, underground mining",
            location="GLO",
        )
        return

    # Convert diesel to liters if necessary.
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
        electricity_exchange["amount"] = (
            electricity_exchange.get("amount", 0) + electricity_additional
        )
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
        add_exchange_from_background_or_additional(
            bg_db=bg_db,
            activity=activity,
            exchange=exchange,
            activities=activities,
            amount=electricity_additional,
            parameter_name=parameter_name,
            product_name="battery electric building machine",
            producer_name="usage, battery electric building machine",
            location="GLO",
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
def apply_low_t_heat_electrification(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str,
    parameter_name: str,
) -> None:
    """
    Applies low T heat electrification parameter to an activity by replacing heat with electricity.
    This applies to fuel boilers being substituted by electric boilers (99%
    efficiency) and furnace start-up or auxiliary heat processes powered by
    LPG/LFO substituted by electric resistance furnaces (99% efficiency)
    (Frauenhofer ISI, 2024).

    (...)
    Args:
        parameter_value (float): Fraction of heat to replace with electricity
            (e.g., 0.3 for 30% replacement).
    """
    # Calculate new exchange value for heat
    original_heat_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)

    source_product = infer_carrier_from_source_product(exchange.get("name", ""))
    
    # If the exchange is not in energy units, estimate heat by applying the
    # fuel-boiler efficiency.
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

    # Reduce biosphere exchanges if the heat source exchange is in mass units
    # and biosphere flows exist in the activity.
    if exchange.get("unit") == "kilogram" and activity.get("exchanges", []):
        reduce_environmental_exchanges(
            activity=activity,
            fuel=source_product,
            amount=heat_energy,
            unit=exchange.get("unit"),
        )

@register_handler("high T heat generation via H2")
def apply_high_t_heat_generation_via_h2(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str,
    parameter_name: str,
) -> None:
    """
    Applies high T heat generation via H2 by replacing fossil heat with
    hydrogen-based heat.

    (...)
    Args:
        parameter_value (float): Fraction of heat to replace with hydrogen
            (e.g., 0.3 for 30% replacement).
    """
    # Calculate new exchange value for heat
    original_heat_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)

    # If the exchange unit is in energy
    if exchange.get("unit") == "megajoule": 

        add_exchange_from_background_or_additional(
            bg_db=bg_db,
            activity=activity,
            exchange=exchange,
            activities=activities,
            amount=original_heat_amount * parameter_value,
            parameter_name=parameter_name,
            product_name="heat, district or industrial, hydrogen",
            producer_name="heat production, from hydrogen-fired one gigawatt gas turbine",
            location="GLO",
        )

    # If the exchange unit is in weight
    elif exchange.get("unit") in {"kilogram", "cubic meter"}:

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
        # Reduce environmental emissions from fossil fuel combustion.
        reduce_environmental_exchanges(
            activity=activity,
            fuel=source_product,
            amount=original_heat_amount * parameter_value,
            unit=exchange.get("unit"),
        )


@register_handler("tailings bioleaching")
def apply_tailings_bioleaching(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str,
    parameter_name: str,
) -> None:
    """
    Applies bioleaching by substituting current tailings management practices
    with bioleaching.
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
    add_exchange_from_background_or_additional(
        bg_db=bg_db,
        activity=activity,
        exchange=exchange,
        activities=activities,
        amount=bioleached_tailings,
        parameter_name=parameter_name,
        product_name="sulfidic tailings, generic",
        producer_name="treatment of sulfidic tailings, generic, bioleaching",
        location="GLO",
    )


@register_handler("tailings backfilling")
def apply_tailings_backfilling(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str,
    parameter_name: str,
) -> None:
    """
    Applies tailings backfilling by changing the tailings management practice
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
    add_exchange_from_background_or_additional(
        bg_db=bg_db,
        activity=activity,
        exchange=exchange,
        activities=activities,
        amount=backfilled_tailings,
        parameter_name=parameter_name,
        product_name="sulfidic tailings, generic",
        producer_name="treatment of sulfidic tailings, generic, backfilling",
        location="GLO",
    )


###################################### Process Efficiency ######################################

@register_handler("energy efficiency M/C")
def apply_energy_efficiency_mc(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str,
) -> None:
    """
    (...)
    Args:
        parameter_value (float): Fractional reduction in energy use (e.g., 0.2 for 20% reduction)
    """
    scale_exchange_amount(exchange, 1 - parameter_value)

@register_handler("energy efficiency P/R")
def apply_energy_efficiency_pr(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str,
) -> None:
    """
    (...)
    Args:
        parameter_value (float): Fractional reduction in energy use (e.g., 0.2 for 20% reduction)
    """
    scale_exchange_amount(exchange, 1 - parameter_value)


@register_handler("material efficiency M/C")
def apply_material_efficiency_mc(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str,
) -> None:
    """
    (...)
    Args:
        parameter_value (float): Fractional reduction in material use (e.g., 0.2 for 20% reduction)
    """
    scale_exchange_amount(exchange, 1 - parameter_value)

@register_handler("material efficiency P/R")
def apply_material_efficiency_pr(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str,
) -> None:
    """
    (...)
    Args:
        parameter_value (float): Fractional reduction in material use (e.g., 0.2 for 20% reduction)
    """
    scale_exchange_amount(exchange, 1 - parameter_value)


@register_handler("recovery efficiency M/C")
def apply_recovery_efficiency_mc(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str,
) -> None:
    """
    (...)
    Args:
        parameter_value (float): Fractional increase in recovery efficiency
            (e.g., 0.2 for 20% increase), reducing input exchanges.
    """
    scale_exchange_amount(exchange, 1 - parameter_value)

@register_handler("recovery efficiency P/R")
def apply_recovery_efficiency_pr(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str,
) -> None:
    """
    (...)
    Args:
        parameter_value (float): Fractional increase in recovery efficiency
            (e.g., 0.2 for 20% increase), reducing input exchanges.
    """
    scale_exchange_amount(exchange, 1 - parameter_value)

######################################## Material Inputs ########################################

@register_handler("biobased reductant")
def apply_biobased_reductant(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str,
    parameter_name: str,
) -> None:
    """
    Substitutes a fraction of the reductant with an alternative reductant.

    (...)
    Args:
        parameter_value (float): Fraction of reductant to substitute
            (e.g., 0.3 for 30% substitution).
    """
    unit = exchange.get("unit")

    # Only consider mass-based (kilogram) or energy-based (megajoule) exchanges.
    if unit not in ("kilogram", "megajoule"):
        return

    original_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)
    replaced_amount = original_amount * parameter_value

    # Convert megajoule to kilogram so the alternative reductant is added in mass units.
    if unit == "megajoule":
        carrier = infer_carrier_from_source_product(exchange.get("name", ""))
        alternative_amount = convert_energy(
            source_carrier=carrier,
            source_unit="megajoule",
            source_amount=replaced_amount,
            target_carrier=carrier,
            target_unit="kilogram",
        )
    else:
        alternative_amount = replaced_amount

    add_exchange_from_background_or_additional(
        bg_db=bg_db,
        activity=activity,
        exchange=exchange,
        activities=activities,
        amount=alternative_amount,
        parameter_name=parameter_name,
        product_name="pelletized biocarbon",
        producer_name="pelletized biocarbon production",
        location="GLO",
    )


@register_handler("water circularity")
def apply_water_circularity(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str,
    parameter_name: str,
) -> None:
    """
    Applies water circularity by reducing freshwater use and adding recovered
    water from slurry dewatering.

    Args:
        parameter_value (float): Fractional reduction in water use (e.g., 0.2 for 20% reduction)
    """

    global _water_circularity_warning_emitted
    # Warn once for high recirculation values that may underestimate energy requirements.
    if parameter_value > 0.4 and not _water_circularity_warning_emitted:
        print(
            f"Warning: Water circularity parameter value of {parameter_value} "
            "is quite high. This may lead to underestimated energy requirements."
        )
        _water_circularity_warning_emitted = True

    original_amount = exchange.get("amount", 0)

    # Check if the exchange is an input of water (positive amount)
    if parameter_value > 0:
        scale_exchange_amount(exchange, 1 - parameter_value)

    recirculated_amount = original_amount * parameter_value
    if recirculated_amount > 0:
        add_exchange_from_background_or_additional(
            bg_db=bg_db,
            activity=activity,
            exchange=exchange,
            activities=activities,
            amount=recirculated_amount,
            parameter_name=parameter_name,
            product_name="water, recovered from slurry",
            producer_name="flotation and mechanical dewatering of slurry",
            location="GLO",
        )


@register_handler("water source")
def apply_water_source(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str,
    parameter_name: str,
) -> None:
    """
    Applies water source substitution by replacing a fraction of freshwater
    with desalinated seawater from reverse osmosis.

    Args:
        parameter_value (float): Fraction of freshwater to replace with desalinated seawater
            (e.g., 0.3 for 30% replacement).
    """
    original_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)
    alternative_amount = original_amount * parameter_value

    add_exchange_from_background_or_additional(
        bg_db=bg_db,
        activity=activity,
        exchange=exchange,
        activities=activities,
        amount=alternative_amount,
        parameter_name=parameter_name,
        product_name="tap water",
        producer_name="tap water production, seawater reverse osmosis, conventional pretreatment, baseline module, single stage",
        location="GLO",
    )


######################################### Energy Inputs #########################################

@register_handler("on-site renewable electricity")
def apply_on_site_renewable_electricity(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str,
    parameter_name: str,
) -> None:
    """
    Reduces grid electricity consumption by on-site renewable electricity generation.

    (...)
    Args:
        parameter_value (float): Fraction of grid electricity replaced by
            on-site renewable electricity (e.g., 0.3 for 30% replacement).

    """
    original_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)
    adjusted_amount = original_amount * parameter_value

    add_exchange_from_background_or_additional(
        bg_db=bg_db,
        activity=activity,
        exchange=exchange,
        activities=activities,
        amount=adjusted_amount,
        parameter_name=parameter_name,
        product_name="electricity, high voltage",
        producer_name=(
            "electricity production, renewable energy system, on-site, with "
            "LFP battery storage"
        ),
        location="GLO",
    )