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
    _add_parameter_comment,
    add_biosphere_exchange,
    add_exchange_from_background,
    add_exchange_from_background_or_additional,
    find_electricity_exchange,
    find_exchange_by_name,
    find_supplying_activity,
    get_production_amount,
    scale_and_comment_exchange,
    scale_exchange_amount,
)
from ..utils.energy_conversion_utils import convert_energy, infer_carrier_from_source_product
from ..utils.load_utils import load_yaml
from ..utils.mol_conversion_utils import convert_mol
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

# Hidden key stashed on an activity dict to accumulate biobased-reductant CO2 state across the
# handler's multiple calls on that activity (e.g. once for coke, once for hard coal) within one
# apply_parameters() pass. Safe to store here: apply_parameters always runs against a fresh
# copy.deepcopy() of the base activities per scenario (see export_scenario_difference.py), so the
# key never leaks between scenarios, and downstream consumers (link_internal, the SDF's
# _coordinate_amounts) only read specific known fields off activity/exchange dicts and ignore
# anything else -- the same way an ad hoc "comment" key on an exchange is already tolerated.
_BIOBASED_REDUCTANT_STATE_KEY = "_biobased_reductant_co2_state"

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


@register_handler("H2 plasma reduction FeNi")
def apply_h2_plasma_reduction_feni(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str,
    parameter_name: str,
) -> None:
    """
    Substitutes FeNi from the rotary-kiln electric furnace (RKEF) route with FeNi from
    hydrogen-plasma smelting reduction (HPSR), 1:1 per kg of FeNi (Manzoor et al., 2025).

    (...)
    Args:
        parameter_value (float): Fraction of RKEF FeNi supplied via HPSR instead
            (e.g., 0.5 for 50% substitution).
    """
    original_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)

    add_exchange_from_background_or_additional(
        bg_db=bg_db,
        activity=activity,
        exchange=exchange,
        activities=activities,
        amount=original_amount * parameter_value,
        parameter_name=parameter_name,
        product_name="FeNi",
        producer_name=(
            "Purification and refining of ferronickel (FeNi) - "
            "hydrogen-plasma smelting reduction (HPSR)"
        ),
        location="GLO",
    )

# TODO: move to db modification utils script
def _was_modified_by(exchange: dict[str, Any], parameter_name: str) -> bool:
    """
    Check whether an exchange comment already records a change by a parameter.

    Args:
        exchange (dict[str, Any]): Exchange dictionary to check.
        parameter_name (str): Name of the parameter.

    Returns:
        bool: True when the exchange comment mentions the parameter.
    """
    return f'Applying the parameter "{parameter_name}"' in str(exchange.get("comment") or "")

# TODO: move helper functions into separate script? Refractor to reuse across parameters?
def _scale_electrolysis_for_low_consumable_anode(
    electrolysis: dict[str, Any],
    parameter_value: float,
    parameter_name: str,
) -> None:
    """
    Scales the electrolysis electricity demand to the low consumable anode cell and
    reduces the fossil CO2 from carbon anode consumption. The electrolysis activity is
    scaled only once, even if several activities consume it.

    Args:
        electrolysis (dict[str, Any]): Electrolysis activity, modified in place.
        parameter_value (float): Share of Al produced with the low consumable anode.
        parameter_name (str): Name of the applied parameter.
    """
    electricity_exchange = find_electricity_exchange(electrolysis)
    if electricity_exchange is None:
        print(
            f"Warning: No electricity exchange found in '{electrolysis.get('name')}' "
            f"({electrolysis.get('location')}); electricity not adjusted for {parameter_name}."
        )
        return

    # Electrolysis activities shared by several consumers are scaled only once.
    if _was_modified_by(electricity_exchange, parameter_name):
        print(
            f"Warning: '{electrolysis.get('name')}' ({electrolysis.get('location')}) was "
            f"already adjusted for {parameter_name}; skipping repeated scaling."
        )
        return

    # Share p of Al uses the new cell, the rest (1 - p) keeps the conventional demand.
    electricity_ratio = model_var("LOW_CONSUMABLE_ANODE_ELECTRICITY_RATIO")
    scale_and_comment_exchange(
        electricity_exchange, 1 + parameter_value * (electricity_ratio - 1), parameter_name
    )

    # TODO: carbon-anode related emissions need a more thorough treatment (SO2, PAH, PFCs, ...).
    for exch in electrolysis.get("exchanges", []):
        if exch.get("type") == "biosphere" and exch.get("name") == "Carbon dioxide, fossil":
            scale_and_comment_exchange(exch, 1 - parameter_value, parameter_name)


@register_handler("Low consumable anode use")
def apply_low_consumable_anode(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str,
    parameter_name: str,
) -> None:
    """
    Substitutes the conventional carbon anode of Hall-Heroult electrolysis with a low
    consumable NiFe2O4-NiO-Ni-Cu anode and increases the electricity demand of the
    electrolysis accordingly (Paz et al., 2026).

    The substitute is a usage dataset per kg of Al, so it is added per kg of Al
    electrolysed (the amount of the activity's electrolysis exchange).

    (...)
    Args:
        parameter_value (float): Share of Al produced with the low consumable anode
            (e.g., 0.5 for 50%).
    """
    # TODO: make dataset agnostic - also handle datasets where the anode is a direct input
    # to the electrolysis activity itself (e.g. China).
    scale_exchange_amount(exchange, 1 - parameter_value)

    electrolysis_exchange = find_exchange_by_name(activity, "electrolysis")
    if electrolysis_exchange is None:
        print(
            f"Warning: No electrolysis exchange found in '{activity.get('name')}' "
            f"({activity.get('location')}); {parameter_name} is added per production "
            "amount and electricity is not adjusted."
        )
        aluminium_amount = get_production_amount(activity)
    else:
        aluminium_amount = electrolysis_exchange.get("amount", 0)

    add_exchange_from_background_or_additional(
        bg_db=bg_db,
        activity=activity,
        exchange=exchange,
        activities=activities,
        amount=aluminium_amount * parameter_value,
        parameter_name=parameter_name,
        product_name="Low consumable anode usage",
        producer_name="Low consumable anode usage per 1kg of Al ingot",
        location="GLO",
    )

    if electrolysis_exchange is None:
        return

    electrolysis = find_supplying_activity(activities, electrolysis_exchange)
    if electrolysis is None:
        print(
            f"Warning: Electrolysis activity '{electrolysis_exchange.get('name')}' "
            f"({electrolysis_exchange.get('location')}) not found; electricity not "
            f"adjusted for {parameter_name}."
        )
        return

    _scale_electrolysis_for_low_consumable_anode(electrolysis, parameter_value, parameter_name)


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

    # Estimate the CO2-equivalent carbon content of the biocarbon added (i.e., what would be
    # emitted if it were fully oxidised to CO2), and check whether the activity's existing
    # CO2 + CO biosphere flows (the latter expressed as CO2-equivalent) already account for it.
    calc_co2 = alternative_amount * model_var("PELLETIZED_BIOCARBON_CO2_UPTAKE")

    existing_co2 = 0.0
    existing_co2_exchange = None
    existing_co = 0.0
    for exch in activity.get("exchanges", []):
        if exch.get("type") != "biosphere" or not exch.get("categories"):
            continue
        if exch["categories"][0] != "air":
            continue
        if exch.get("name") == "Carbon dioxide, fossil":
            existing_co2 += exch.get("amount", 0)
            if existing_co2_exchange is None:
                existing_co2_exchange = exch
        elif exch.get("name") == "Carbon monoxide, fossil":
            existing_co += exch.get("amount", 0)

    existing_co_as_co2 = convert_mol(
        convert_from="carbon monoxide", convert_to="carbon dioxide", amount_convert_from=existing_co
    )

    # An activity can have more than one reductant exchange substituted by this same handler
    # (e.g. both coke and hard coal), called once per exchange. A plain per-call comparison
    # against the (already-mutated) running CO2 total would collapse to the max() of the calls'
    # calc_co2 instead of their sum, since each call would see the previous call's own top-up as
    # already-sufficient "existing" CO2. Track the true pre-substitution base (snapshotted once,
    # on the first call for this activity) and the running required total across calls, and set
    # -- not increment -- the CO2 exchange to the max of the two, recomputed fresh each call.
    state = activity.get(_BIOBASED_REDUCTANT_STATE_KEY)
    if state is None:
        state = {"true_base_co2": existing_co2 + existing_co_as_co2, "cumulative_required": 0.0}
        activity[_BIOBASED_REDUCTANT_STATE_KEY] = state

    state["cumulative_required"] += calc_co2
    target_co2_total = max(state["true_base_co2"], state["cumulative_required"])
    final_diff_co2 = target_co2_total - existing_co2 - existing_co_as_co2

    # If the dataset already reports at least as much CO2 (directly, or as CO expressed as
    # CO2-equivalent) as the biocarbon's carbon content requires, there is nothing to add;
    # skip straight to the reductant substitution.
    if final_diff_co2 > 0:
        if existing_co2_exchange is not None:
            existing_co2_exchange["amount"] = (
                existing_co2_exchange.get("amount", 0) + final_diff_co2
            )
            _add_parameter_comment(existing_co2_exchange, final_diff_co2, parameter_name)
        else:
            add_biosphere_exchange(
                activities=activities,
                activity=activity,
                name="Carbon dioxide, fossil",
                categories=("air",),
                amount=final_diff_co2,
                parameter_name=parameter_name,
            )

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