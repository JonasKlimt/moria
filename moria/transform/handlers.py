"""Parameter handlers that modify one exchange of an activity based on a parameter value.

Each handler is registered by parameter name in PARAMETER_HANDLERS and is called by
transform/parametrization.py with the matched exchange. Parameters are grouped according to
the classification in Klimt et al. (2026).
"""

from functools import lru_cache
import inspect
from pathlib import Path
from typing import Any, Callable

from ..utils.db_modification_utils import (
    add_exchange_from_background,
    add_exchange_from_background_or_additional,
    add_to_electricity_exchange,
    find_electricity_exchange,
    find_exchange_by_name,
    find_supplier_dataset,
    find_supplying_activity,
    get_or_create_substituted_copy,
    get_production_amount,
    scale_and_comment_exchange,
    scale_exchange_amount,
    was_modified_by,
)
from ..utils.direct_emissions_utils import (
    reduce_environmental_exchanges,
)
from ..utils.energy_conversion_utils import (
    convert_energy,
    infer_carrier_from_source_product,
)
from ..utils.load_utils import load_yaml
from ..utils.ore_grade_utils import calculate_ore_grade_scaling
from ..utils.other_unit_conversion_utils import convert_unit

MODEL_VARIABLES_FILE = Path(__file__).resolve().parents[1] / "config" / "model_variables.yml"


@lru_cache(maxsize=None)
def model_var(key: str) -> float | tuple[float, float]:
    """Return a model baseline value from the YAML configuration (cached).

    Args:
        key: Name of the model variable in model_variables.yml.

    Returns:
        The baseline as float, or as an (a, b) tuple when the baseline is a mapping.

    Raises:
        KeyError: If the variable is not defined.
    """
    config = load_yaml(MODEL_VARIABLES_FILE) or {}
    baseline = config.get("model", {})[key].get("baseline")

    if isinstance(baseline, dict):
        return float(baseline.get("a")), float(baseline.get("b"))

    return float(baseline)


# Parameter names mapped to their handler functions
PARAMETER_HANDLERS: dict[str, Callable[..., None]] = {}

# Parameters whose handlers use the absolute scenario value and the default themselves
# (ore grade). All other parameters receive the delta between scenario value and default.
DEFAULT_BASED_PARAMETERS: set[str] = set()

# Track one-time warnings to avoid repeated log noise across multiple matching flows.
_water_circularity_warning_emitted = False


def register_handler(parameter: str) -> Callable[[Callable[..., None]], Callable[..., None]]:
    """Register a function as the handler of a parameter.

    A handler is called as handler(activity, exchange, activities, parameter_value, bg_db),
    mutates the exchange (and may add exchanges to the activity) and returns None. Only
    handlers that declare ``parameter_default_value``, ``parameter_name`` or
    ``resource_metals`` receive them.

    For Excel input, parameter_value of all non-ore-grade handlers is the difference between the
    scenario value and the default value (the inventories already embody the default), applied
    to the current exchange amount. Ore-grade handlers receive the absolute scenario value and
    the default and compute the relative change themselves.

    Args:
        parameter: Parameter name as used in parameter_mapping.yml.

    Returns:
        A decorator that registers the function and returns it unchanged.
    """

    def decorator(func: Callable[..., None]) -> Callable[..., None]:
        signature = inspect.signature(func).parameters
        accepts_default = "parameter_default_value" in signature
        accepts_parameter_name = "parameter_name" in signature
        accepts_resource_metals = "resource_metals" in signature
        if accepts_default:
            DEFAULT_BASED_PARAMETERS.add(parameter)

        def wrapper(
            activity: dict[str, Any],
            exchange: dict[str, Any],
            activities: list[dict[str, Any]],
            parameter_value: float,
            bg_db: str | list[dict[str, Any]],
            *,
            parameter_default_value: float | None = None,
            parameter_name: str,
            resource_metals: list[str] | None = None,
        ) -> None:
            kwargs: dict[str, Any] = {}
            if accepts_resource_metals:
                kwargs["resource_metals"] = resource_metals
            if accepts_default:
                kwargs["parameter_default_value"] = parameter_default_value
            if accepts_parameter_name:
                kwargs["parameter_name"] = parameter_name
            return func(activity, exchange, activities, parameter_value, bg_db, **kwargs)

        PARAMETER_HANDLERS[parameter] = wrapper
        return func

    return decorator


############################################ Ore Grade ############################################
# TODO: move all helper fucntions in utils scripts?

ORE_GRADE_FLOWS_FILE = Path(__file__).resolve().parents[1] / "config" / "ore_grade_flows.yml"
ORE_GRADE_GENERIC_RELATION = "ORE_GRADE_GENERIC_RELATION"
ORE_GRADE_METAL_RELATION = "ORE_GRADE_METAL_RELATION"


@lru_cache(maxsize=None)
def _ore_scaled_flow_config() -> dict[str, Any]:
    """Return the flow lists of ore_grade_flows.yml (cached), with names in lower case."""
    config = load_yaml(ORE_GRADE_FLOWS_FILE)["ore_scaled_flows"]
    return {
        flow_type: {key: [value.lower() for value in values] for key, values in block.items()}
        for flow_type, block in config.items()
    }


def _contains_any(name: str, terms: list[str]) -> bool:
    """Return True if the lower-case name contains any of the terms."""
    return any(term in name for term in terms)


def _is_ore_scaled_flow(exchange: dict[str, Any]) -> bool:
    """Check whether an exchange scales with the ore mass handled (see ore_grade_flows.yml).

    Args:
        exchange: Technosphere or biosphere exchange.

    Returns:
        True for land use, in-ground resources (not water) and mining residues/waste.
    """
    config = _ore_scaled_flow_config()
    name = exchange.get("name", "").lower()

    if exchange.get("type") == "biosphere":
        block = config["biosphere"]
        categories = "::".join(exchange.get("categories") or ()).lower()
        return categories in block["categories_included"] and not _contains_any(
            name, block["names_excluded"]
        )

    block = config["technosphere"]
    return _contains_any(name, block["names_included"]) and not _contains_any(
        name, block["names_excluded"]
    )


def _is_resource_metal_flow(exchange: dict[str, Any], resource_metals: list[str] | None) -> bool:
    """Check whether an exchange is the in-ground resource flow of a target metal.

    Args:
        exchange: Technosphere or biosphere exchange.
        resource_metals: Lower-case metal names from the parameter mapping.

    Returns:
        True for in-ground biosphere flows whose name contains one of the metals.
    """
    if not resource_metals or exchange.get("type") != "biosphere":
        return False
    categories = "::".join(exchange.get("categories") or ()).lower()
    return categories == "natural resource::in ground" and _contains_any(
        exchange.get("name", "").lower(), resource_metals
    )


def _apply_ore_grade(
    exchange: dict[str, Any],
    parameter_value: float,
    parameter_default_value: float | None,
    ore_grade_energy_relation: str,
    scale_all_with_ore_mass: bool = False,
    resource_metals: list[str] | None = None,
) -> None:
    """Scale an input exchange with the ore-grade-driven change in energy demand.

    The relation is energy = a * (ore grade ^ b). Exchange inputs are multiplied with the
    relative change in energy demand based on the change from the default to the scenario
    ore grade. Exchanges that scale with the ore mass handled (land use, in-ground resources,
    residues) use the generic relation (a=1, b=-1) instead. In-ground flows of the target
    metals decrease with the ore grade itself (a=1, b=1).

    Args:
        exchange: Exchange to scale, modified in place. Production exchanges are skipped.
        parameter_value: Scenario ore grade value.
        parameter_default_value: Default ore grade value.
        ore_grade_energy_relation: Name of the (a, b) relation in model_variables.yml.
        scale_all_with_ore_mass: Use the generic relation for every exchange.
        resource_metals: Target metals whose in-ground flow scales with the ore grade.
    """
    if exchange.get("type") == "production":
        return

    if _is_resource_metal_flow(exchange, resource_metals):
        ore_grade_energy_relation = ORE_GRADE_METAL_RELATION
    elif scale_all_with_ore_mass or _is_ore_scaled_flow(exchange):
        ore_grade_energy_relation = ORE_GRADE_GENERIC_RELATION

    a, b = model_var(ore_grade_energy_relation)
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
            bg_db: str | list[dict[str, Any]],
            parameter_default_value: float | None = None,
            resource_metals: list[str] | None = None,
            _relation_key: str = relation_key,
        ) -> None:
            _apply_ore_grade(
                exchange,
                parameter_value,
                parameter_default_value,
                _relation_key,
                resource_metals=resource_metals,
            )


_register_ore_grade_handlers()


@register_handler("ore grade other")
def _apply_ore_grade_other(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str | list[dict[str, Any]],
    parameter_default_value: float | None = None,
) -> None:
    """Scale all exchanges of commodities without a specific ore-grade relation with 1 / G."""
    _apply_ore_grade(
        exchange,
        parameter_value,
        parameter_default_value,
        ORE_GRADE_GENERIC_RELATION,
        scale_all_with_ore_mass=True,
    )


######################################## New Technology ########################################


def _replace_diesel_with_electricity(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str | list[dict[str, Any]],
    parameter_name: str,
) -> None:
    """Replace a share of a diesel exchange with the equivalent electricity.

    The diesel exchange is scaled down, electricity is added using the mining truck
    diesel-to-electricity ratio, and the diesel combustion emissions are reduced. Machine
    hours are substituted with the battery electric building machine instead.

    Args:
        activity: Activity to modify.
        exchange: Diesel (or machine-hours) exchange, modified in place.
        activities: Complete wurst database, searched for additional inventories.
        parameter_value: Fraction of diesel to replace with electricity (e.g., 0.3).
        bg_db: Background database name or wurst list.
        parameter_name: Name of the applied parameter.
    """
    unit = exchange.get("unit")
    if unit == "unit" or "kilometer" in unit:
        return  # skip if exchange is not an energy exchange

    original_diesel_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)
    diesel_energy = original_diesel_amount * parameter_value

    # Exchange a machine-operation dataset in hours with its equivalent from the additional LCI.
    if unit == "hour":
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

    diesel_energy_liter = (
        diesel_energy
        if unit == "liter"
        else convert_energy(
            source_carrier="diesel",
            source_unit=unit,
            source_amount=diesel_energy,
            target_carrier="diesel",
            target_unit="liter",
        )
    )
    electricity_additional = diesel_energy_liter * model_var("MINING_TRUCKS_DIESEL_TO_ELECTRICITY")
    add_to_electricity_exchange(activity, exchange, bg_db, electricity_additional, parameter_name)

    if "building machine" in exchange.get("name", "").lower():
        # Battery electric building machine dataset as proxy from additional_inventories.xlsx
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
            activity=activity, fuel="diesel", amount=diesel_energy, unit=unit
        )


@register_handler("mine electrification")
def apply_mine_electrification(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str | list[dict[str, Any]],
    parameter_name: str,
) -> None:
    """Reduce diesel consumption of mining and add the equivalent electricity.

    Args:
        activity: Activity to modify.
        exchange: Diesel exchange being processed, modified in place.
        activities: Complete wurst database.
        parameter_value: Fraction of diesel to replace with electricity (e.g., 0.3 for 30%).
        bg_db: Background database name or wurst list.
        parameter_name: Name of the applied parameter.
    """
    _replace_diesel_with_electricity(
        activity, exchange, activities, parameter_value, bg_db, parameter_name
    )


@register_handler("electrification of equipment")
def apply_electrification_of_equipment(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str | list[dict[str, Any]],
    parameter_name: str,
) -> None:
    """Reduce diesel consumption of equipment in purification/refining and add electricity.

    The mining truck diesel-to-electricity conversion is used as proxy for other equipment in
    the absence of specific data.

    Args:
        activity: Activity to modify.
        exchange: Diesel exchange being processed, modified in place.
        activities: Complete wurst database.
        parameter_value: Fraction of diesel to replace with electricity (e.g., 0.3 for 30%).
        bg_db: Background database name or wurst list.
        parameter_name: Name of the applied parameter.
    """
    _replace_diesel_with_electricity(
        activity, exchange, activities, parameter_value, bg_db, parameter_name
    )


@register_handler("low T heat electrification")
def apply_low_t_heat_electrification(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str | list[dict[str, Any]],
    parameter_name: str,
) -> None:
    """Replace low temperature heat from fuels with electricity.

    Fuel boilers are substituted by electric boilers (99% efficiency) and furnace start-up or
    auxiliary heat from LPG/LFO by electric resistance furnaces (99% efficiency)
    (Frauenhofer ISI, 2024).

    Args:
        activity: Activity to modify.
        exchange: Heat source exchange being processed, modified in place.
        activities: Complete wurst database.
        parameter_value: Fraction of heat to replace with electricity (e.g., 0.3 for 30%).
        bg_db: Background database name or wurst list.
        parameter_name: Name of the applied parameter.
    """
    original_heat_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)

    source_product = infer_carrier_from_source_product(exchange.get("name", ""))

    # If the exchange is not in energy units, estimate heat by applying the
    # fuel-boiler efficiency.
    heat_amount = original_heat_amount
    if "heat" not in exchange.get("name", "").lower():
        heat_amount = original_heat_amount * model_var("FUEL_HEAT_EFFICIENCY")

    heat_energy = (heat_amount * parameter_value) / model_var("ELECTRIC_HEAT_EFFICIENCY")

    electric_energy = convert_energy(
        source_carrier=source_product,
        source_unit=exchange.get("unit"),
        source_amount=heat_energy,
        target_carrier="electricity",
        target_unit="kilowatt hour",
    )
    add_to_electricity_exchange(activity, exchange, bg_db, electric_energy, parameter_name)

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
    bg_db: str | list[dict[str, Any]],
    parameter_name: str,
) -> None:
    """Replace fossil high temperature heat with hydrogen-based heat.

    Args:
        activity: Activity to modify.
        exchange: Fossil heat exchange being processed, modified in place.
        activities: Complete wurst database.
        parameter_value: Fraction of heat to replace with hydrogen (e.g., 0.3 for 30%).
        bg_db: Background database name or wurst list.
        parameter_name: Name of the applied parameter.
    """
    unit = exchange.get("unit")
    if unit not in {"megajoule", "kilogram", "cubic meter"}:
        return  # skip if exchange is not in energy or mass units
    
    original_heat_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)
    replaced_amount = original_heat_amount * parameter_value

    if unit == "megajoule":
        add_exchange_from_background_or_additional(
            bg_db=bg_db,
            activity=activity,
            exchange=exchange,
            activities=activities,
            amount=replaced_amount,
            parameter_name=parameter_name,
            product_name="heat, district or industrial, hydrogen",
            producer_name="heat production, from hydrogen-fired one gigawatt gas turbine",
            location="GLO",
        )

    elif unit in {"kilogram", "cubic meter"}:
        source_product = infer_carrier_from_source_product(exchange.get("name", ""))

        hydrogen_equivalent = convert_energy(
            source_carrier=source_product,
            source_unit=unit,
            source_amount=replaced_amount,
            target_carrier="hydrogen",
            target_unit="kilogram",
        )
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
            activity=activity, fuel=source_product, amount=replaced_amount, unit=unit
        )


@register_handler("steam via heat pump")
def apply_steam_via_heat_pump(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str | list[dict[str, Any]],
    parameter_name: str,
) -> None:
    """Replace conventional steam with steam from a high temperature heat pump.

    Steam in kg is replaced by the heat pump steam dataset, steam in MJ or kWh by the heat
    pump heat dataset. Exchanges in other units are left untouched.

    Args:
        activity: Activity to modify.
        exchange: Steam exchange being processed, modified in place.
        activities: Complete wurst database.
        parameter_value: Share of steam to replace with heat pump steam (e.g., 0.3 for 30%).
        bg_db: Background database name or wurst list.
        parameter_name: Name of the applied parameter.
    """
    unit = exchange.get("unit")
    if unit == "kilogram":
        product_name = "steam, via high temperature heat pump"
        producer_name = "steam production, via high temperature heat pump"
        unit_factor = 1.0
    elif unit in ("megajoule", "kilowatt hour"):
        product_name = "heat, from steam, via high temperature heat pump"
        producer_name = "heat from steam production, via high temperature heat pump"
        unit_factor = model_var("MJ_PER_KWH") if unit == "kilowatt hour" else 1.0
    else:
        return

    original_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)

    add_exchange_from_background_or_additional(
        bg_db=bg_db,
        activity=activity,
        exchange=exchange,
        activities=activities,
        amount=original_amount * parameter_value * unit_factor,
        parameter_name=parameter_name,
        product_name=product_name,
        producer_name=producer_name,
        location="GLO",
    )


@register_handler("tailings bioleaching")
def apply_tailings_bioleaching(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str | list[dict[str, Any]],
    parameter_name: str,
) -> None:
    """Substitute current sulfidic tailings management practices with bioleaching.

    Args:
        activity: Activity to modify.
        exchange: Tailings exchange being processed, modified in place.
        activities: Complete wurst database.
        parameter_value: Fraction of tailings treated with bioleaching.
        bg_db: Background database name or wurst list.
        parameter_name: Name of the applied parameter.
    """
    original_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)

    add_exchange_from_background_or_additional(
        bg_db=bg_db,
        activity=activity,
        exchange=exchange,
        activities=activities,
        amount=original_amount * parameter_value,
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
    bg_db: str | list[dict[str, Any]],
    parameter_name: str,
) -> None:
    """Change sulfidic tailings management from impoundment to backfilling.

    Args:
        activity: Activity to modify.
        exchange: Tailings exchange being processed, modified in place.
        activities: Complete wurst database.
        parameter_value: Fraction of tailings management practices to be changed.
        bg_db: Background database name or wurst list.
        parameter_name: Name of the applied parameter.
    """
    original_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)

    add_exchange_from_background_or_additional(
        bg_db=bg_db,
        activity=activity,
        exchange=exchange,
        activities=activities,
        amount=original_amount * parameter_value,
        parameter_name=parameter_name,
        product_name="sulfidic tailings, generic",
        producer_name="treatment of sulfidic tailings, generic, backfilling",  # TODO: check difference with ecoivnent process: hazardous waste, for underground deposit
        location="GLO",
    )


@register_handler("H2 plasma reduction FeNi")
def apply_h2_plasma_reduction_feni(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str | list[dict[str, Any]],
    parameter_name: str,
) -> None:
    """Substitute rotary-kiln electric furnace (RKEF) FeNi with hydrogen-plasma FeNi.

    The substitution is 1:1 per kg of FeNi (Manzoor et al., 2025).

    Args:
        activity: Activity to modify.
        exchange: FeNi exchange being processed, modified in place.
        activities: Complete wurst database.
        parameter_value: Fraction of RKEF FeNi supplied via HPSR instead (e.g., 0.5).
        bg_db: Background database name or wurst list.
        parameter_name: Name of the applied parameter.
    """
    original_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)

    add_exchange_from_background_or_additional(
        bg_db=bg_db,
        activity=activity,
        exchange=exchange,
        activities=activities,
        amount=original_amount * parameter_value,
        parameter_name=parameter_name,
        product_name="ferronickel (FeNi)",
        producer_name=(
            "purification and refining of ferronickel (FeNi) - hydrogen-plasma smelting reduction (HPSR)"
        ),
        location="GLO",
    )


@register_handler("low consumable anode use")
def apply_low_consumable_anode(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str | list[dict[str, Any]],
    parameter_name: str,
) -> None:
    """Substitute the carbon anode of Hall-Heroult electrolysis with a low consumable anode.

    The NiFe2O4-NiO-Ni-Cu anode (Paz et al., 2026) increases the electricity demand of the
    electrolysis. The substitute is a usage dataset per kg of Al, so it is added per kg of Al
    produced (the production amount of the activity). The electricity and CO2 emissions are
    scaled in the electrolysis activity: the supplier of the activity's electrolysis exchange, or
    the activity itself if its name contains "electrolysis".

    Args:
        activity: Activity to modify.
        exchange: Carbon anode exchange being processed, modified in place.
        activities: Complete wurst database.
        parameter_value: Share of Al produced with the low consumable anode (e.g., 0.5).
        bg_db: Background database name or wurst list.
        parameter_name: Name of the applied parameter.
    """
    scale_exchange_amount(exchange, 1 - parameter_value)

    # low consumable anode amount is per kg of Al produced (see addtional_inventories.xlsx)
    aluminium_amount = get_production_amount(activity)

    add_exchange_from_background_or_additional(
        bg_db=bg_db,
        activity=activity,
        exchange=exchange,
        activities=activities,
        amount=aluminium_amount * parameter_value,
        parameter_name=parameter_name,
        product_name="low consumable anode usage",
        producer_name="low consumable anode usage per 1kg of Al ingot",
        location="GLO",
    )

    # The electrolysis is either an input of the activity holding the anode (like in Lai et al.,
    # 2025) or the activity itself, with the anode as its own input.
    electrolysis_exchange = find_exchange_by_name(activity, "electrolysis")
    if electrolysis_exchange is not None:
        electrolysis = find_supplying_activity(activities, electrolysis_exchange)
    elif "electrolysis" in activity.get("name", "").lower():
        electrolysis = activity
    else:
        print(
            f"Warning: No electrolysis exchange found in '{activity.get('name')}' "
            f"({activity.get('location')}); {parameter_name} is added per production "
            "amount and electricity is not adjusted."
        )
        return

    if electrolysis is None:
        return

    # Electrolysis activities shared by several consumers are scaled only once.
    electricity_exchange = find_electricity_exchange(electrolysis)
    if electricity_exchange is None or was_modified_by(electricity_exchange, parameter_name):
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


###################################### Process Efficiency ######################################


def _register_reduction_handlers() -> None:
    """Register the efficiency handlers, which all scale the exchange down by the parameter.

    Energy and material efficiency reduce the use of the exchange by the given fraction.
    Recovery efficiency is the fractional increase in recovery, reducing input exchanges.
    """
    parameter_names = (
        "energy efficiency M/C",
        "energy efficiency P/R",
        "material efficiency M/C",
        "material efficiency P/R",
        "recovery efficiency M/C",
        "recovery efficiency P/R",
    )

    for parameter_name in parameter_names:

        @register_handler(parameter_name)
        def _handler(
            activity: dict[str, Any],
            exchange: dict[str, Any],
            activities: list[dict[str, Any]],
            parameter_value: float,
            bg_db: str | list[dict[str, Any]],
        ) -> None:
            scale_exchange_amount(exchange, 1 - parameter_value)


_register_reduction_handlers()


######################################## Material Inputs ########################################


# Parameters whose handlers can add whole activities to the database
# Needed for superstrucutre mode
# TODO: find better/more generic way
ACTIVITY_CREATING_PARAMETERS: set[str] = {"biobased reductant"}


@register_handler("biobased reductant")
def apply_biobased_reductant(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str | list[dict[str, Any]],
    parameter_name: str,
) -> None:
    """Substitute a fraction of a reductant with pelletized biocarbon.

    Heat exchanges in megajoule (coal/coke heat) are moved to a copy of their heat dataset
    with biocarbon instead of coke/coal; other exchanges are substituted directly.

    Args:
        activity: Activity to modify.
        exchange: Reductant exchange being processed, modified in place.
        activities: Complete wurst database.
        parameter_value: Fraction of reductant to substitute (e.g., 0.3 for 30%).
        bg_db: Background database name or wurst list.
        parameter_name: Name of the applied parameter.
    """
    unit = exchange.get("unit")

    if unit == "megajoule" and "heat" in exchange.get("name", "").lower():
        supplier = find_supplier_dataset(activities, bg_db, exchange)
        biobased_heat = (
            get_or_create_substituted_copy(
                supplier,
                activity.get("database"),
                activities,
                name_terms=("hard coal coke", "coal coke", "hard coal"),
                new_term="bio-based coke",
                names_included=("coke", "coal"),
                names_excluded=("coal gas", "heat"),
                units=("kilogram", "megajoule"),
                substitute=lambda heat_copy, reductant: apply_biobased_reductant(
                    heat_copy, reductant, activities, 1.0, bg_db, parameter_name=parameter_name
                ),
            )
            if supplier is not None
            else None
        )
        if biobased_heat is None:
            print(
                f"Warning: '{parameter_name}' skipped heat exchange '{exchange.get('name')}' of "
                f"'{activity.get('name')}': supplier or coke/coal input not found."
            )
            return

        original_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)
        add_exchange_from_background_or_additional(
            bg_db=bg_db,
            activity=activity,
            exchange=exchange,
            activities=activities,
            amount=original_amount * parameter_value,
            parameter_name=parameter_name,
            product_name=biobased_heat["reference product"],
            producer_name=biobased_heat["name"],
            location=biobased_heat["location"],
        )
        return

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
    bg_db: str | list[dict[str, Any]],
    parameter_name: str,
) -> None:
    """Reduce freshwater use and add recovered water from slurry dewatering.

    Args:
        activity: Activity to modify.
        exchange: Water input exchange being processed, modified in place.
        activities: Complete wurst database.
        parameter_value: Fractional reduction in water use (e.g., 0.2 for 20%).
        bg_db: Background database name or wurst list.
        parameter_name: Name of the applied parameter.
    """
    global _water_circularity_warning_emitted
    # Warn once for high recirculation values that may underestimate energy requirements.
    if parameter_value > 0.4 and not _water_circularity_warning_emitted:
        print(
            f"Warning: Water circularity parameter value of {parameter_value} "
            "is quite high. This may lead to underestimated energy requirements."
        )
        _water_circularity_warning_emitted = True

    original_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)

    # Recovered water from slurry is given in cubic meter.
    recirculated_amount = convert_unit(
        "water", original_amount * parameter_value, exchange.get("unit"), "cubic meter"
    )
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
    bg_db: str | list[dict[str, Any]],
    parameter_name: str,
) -> None:
    """Replace a fraction of freshwater with desalinated seawater from reverse osmosis.

    Args:
        activity: Activity to modify.
        exchange: Freshwater exchange being processed, modified in place.
        activities: Complete wurst database.
        parameter_value: Fraction of freshwater to replace (e.g., 0.3 for 30%).
        bg_db: Background database name or wurst list.
        parameter_name: Name of the applied parameter.
    """
    original_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)

    # Desalinated tap water is given in kilogram.
    add_exchange_from_background_or_additional(
        bg_db=bg_db,
        activity=activity,
        exchange=exchange,
        activities=activities,
        amount=convert_unit(
            "water", original_amount * parameter_value, exchange.get("unit"), "kilogram"
        ),
        parameter_name=parameter_name,
        product_name="tap water",
        producer_name=(
            "tap water production, seawater reverse osmosis, conventional pretreatment, "
            "baseline module, single stage"
        ),
        location="GLO",
    )


######################################### Energy Inputs #########################################


@register_handler("on-site renewable electricity")
def apply_on_site_renewable_electricity(
    activity: dict[str, Any],
    exchange: dict[str, Any],
    activities: list[dict[str, Any]],
    parameter_value: float,
    bg_db: str | list[dict[str, Any]],
    parameter_name: str,
) -> None:
    """Reduce grid electricity consumption by on-site renewable electricity generation.

    Args:
        activity: Activity to modify.
        exchange: Grid electricity exchange being processed, modified in place.
        activities: Complete wurst database.
        parameter_value: Fraction of grid electricity replaced by on-site renewable
            electricity (e.g., 0.3 for 30%).
        bg_db: Background database name or wurst list.
        parameter_name: Name of the applied parameter.
    """
    original_amount, _ = scale_exchange_amount(exchange, 1 - parameter_value)

    add_exchange_from_background_or_additional(
        bg_db=bg_db,
        activity=activity,
        exchange=exchange,
        activities=activities,
        amount=original_amount * parameter_value,
        parameter_name=parameter_name,
        product_name="electricity, high voltage",
        producer_name=(
            "electricity production, renewable energy system, on-site, with LFP battery storage"
        ),
        location="GLO",
    )
