"""Calculate direct combustion emissions of fuels and subtract them from biosphere exchanges.

Input is a fuel amount and unit from a parameter handler; output is a reduction of the
matching CO2, CH4 and N2O biosphere exchanges of the activity being modified.
"""

from typing import Any

from .energy_conversion_utils import convert_energy

# --- Direct emission factors (per unit of energy) ---
# Default emission factors from IPCC (2006) for direct combustion emissions,
# expressed in kg of gas per MJ of fuel (net calorific basis),
# for the manufacturing industries and construction sector.
FUEL_EMISSION_FACTORS: dict[str, dict[str, float]] = {
    "diesel": {
        "carbon dioxide, fossil": 0.0741,
        "methane, fossil": 0.000003,
        "dinitrogen monoxide": 0.0000006,
    },
    "natural gas": {
        "carbon dioxide, fossil": 0.0561,
        "methane, fossil": 0.000001,
        "dinitrogen monoxide": 0.0001,
    },
    "liquefied petroleum gas": {
        "carbon dioxide, fossil": 0.0631,
        "methane, fossil": 0.000001,
        "dinitrogen monoxide": 0.0000001,
    },
    "light fuel oil": {  # "Gas/Diesel Oil" in IPCC (2006)
        "carbon dioxide, fossil": 0.0741,
        "methane, fossil": 0.000003,
        "dinitrogen monoxide": 0.0000006,
    },
    "heavy fuel oil": {  # "Residual Fuel Oil" in IPCC (2006)
        "carbon dioxide, fossil": 0.0774,
        "methane, fossil": 0.000003,
        "dinitrogen monoxide": 0.0000006,
    },
    "coke": {  # "Coke Oven Coke and Lignite Coke" in IPCC (2006)
        "carbon dioxide, fossil": 0.107,
        "methane, fossil": 0.000001,
        "dinitrogen monoxide": 0.0000015,
    },
    "coal": {  # "Coaking Coal" in IPCC (2006)
        "carbon dioxide, fossil": 0.0946,
        "methane, fossil": 0.000001,
        "dinitrogen monoxide": 0.0000015,
    },
}


class DirectEmissionsError(Exception):
    """Raised when direct emission calculations cannot be performed."""


def _calculate_direct_emissions(fuel: str, amount: float, unit: str) -> dict[str, float]:
    """Calculate direct emissions of burning a fuel amount.

    Args:
        fuel: Fuel name (must exist in the emission factors).
        amount: Amount of fuel consumed.
        unit: Unit of fuel consumed (used for conversion to MJ).

    Returns:
        Emissions in kg per gas (CO2, CH4, N2O).

    Raises:
        DirectEmissionsError: If the fuel is unknown.
    """
    fuel_key = fuel.strip().lower()

    if fuel_key not in FUEL_EMISSION_FACTORS:
        raise DirectEmissionsError(f"Unknown fuel '{fuel}'.")

    energy_mj = convert_energy(
        source_carrier=fuel_key,
        source_unit=unit,
        source_amount=amount,
        target_carrier=fuel_key,
        target_unit="megajoule",
    )

    return {gas: energy_mj * factor for gas, factor in FUEL_EMISSION_FACTORS[fuel_key].items()}


def reduce_environmental_exchanges(
    activity: dict[str, Any],
    fuel: str,
    amount: float,
    unit: str,
) -> dict[str, float]:
    """Reduce biosphere exchange amounts by the calculated emissions.

    Each gas is subtracted (floored at zero) from the first biosphere exchange whose name
    contains the gas name.

    Args:
        activity: Activity dict containing exchanges, modified in place.
        fuel: Fuel name (must exist in the emission factors).
        amount: Amount of fuel consumed.
        unit: Unit of fuel consumed (used for conversion to MJ).

    Returns:
        Emissions that were applied per gas.

    Raises:
        DirectEmissionsError: If the fuel is unknown.
    """
    emissions = _calculate_direct_emissions(fuel=fuel, amount=amount, unit=unit)

    applied = {gas: 0.0 for gas in emissions}
    remaining = dict(emissions)

    for exchange in activity.get("exchanges", []):
        if exchange.get("type") != "biosphere":
            continue

        name = exchange.get("name", "").lower()
        for gas_key, emission_amount in list(remaining.items()):
            if emission_amount == 0:
                continue
            # Match exchange name directly against emission key (case-insensitive)
            if gas_key.lower() in name:
                current_amount = exchange.get("amount", 0)
                exchange["amount"] = max(0, current_amount - emission_amount)
                applied[gas_key] = emission_amount
                remaining[gas_key] = 0.0
                break  # Move to next exchange once matched

    return applied
