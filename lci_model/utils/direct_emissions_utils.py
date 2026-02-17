"""Utility functions to calculate direct emissions from fuel combustion and other energy use."""

from typing import Dict

from .energy_conversion_utils import convert_energy


# --- Direct emission factors (per unit of energy) ---
# Default emission factors from IPCC (2006) for direct combustion emissions, expressed in kg of gas per MJ of fuel (net calorific basis), for the manufacturing industries and construction sector.
FUEL_EMISSION_FACTORS: Dict[str, Dict[str, float | str]] = {
	"diesel": {
		"carbon dioxide, fossil": 74.1,
		"methane, fossil": 0.003,
		"dinitrogen monoxide": 0.0006,
	},
	"natural gas": {
        "carbon dioxide, fossil": 56.1,
        "methane, fossil": 0.001,
        "dinitrogen monoxide": 0.0001,
    },
	"liquefied petroleum gas": {
        "carbon dioxide, fossil": 63.1,
        "methane, fossil": 0.001,
        "dinitrogen monoxide": 0.0001,
    },
	"light fuel oil": { # "Gas/Diesel Oil" in IPCC (2006)
        "carbon dioxide, fossil": 74.1,
        "methane, fossil": 0.003,
        "dinitrogen monoxide": 0.0006,
     },
	"heavy fuel oil": { # "Residual Fuel Oil" in IPCC (2006)
        "carbon dioxide, fossil": 77.4,
        "methane, fossil": 0.003,
        "dinitrogen monoxide": 0.0006,
     },
	"coke": { # "Coke Oven Coke and Lignite Coke" in IPCC (2006)
		"carbon dioxide, fossil": 107.0,
		"methane, fossil": 0.01,
		"dinitrogen monoxide": 0.0015,
	},
	"coal": { # "Coaking Coal" in IPCC (2006)
        "carbon dioxide, fossil": 94.6,
        "methane, fossil": 0.01,
        "dinitrogen monoxide": 0.0015,
    },
}


class DirectEmissionsError(Exception):
	"""Raised when direct emission calculations cannot be performed."""


def calculate_direct_emissions(
	fuel: str,
	amount: float,
	unit: str,
) -> Dict[str, float]:
	"""
	Calculate direct emissions for a given fuel and amount.

	Args:
		fuel (str): Fuel name (must exist in factors).
		amount (float): Amount of fuel consumed.
		unit (str): Unit of fuel consumed (used for conversion to MJ).
	Returns:
		Dict[str, float]: Emissions for CO2, CH4, and N2O (kg).
	Raises:
		DirectEmissionsError: If fuel is unknown or unit mismatch occurs.
	"""
	factors = FUEL_EMISSION_FACTORS
	fuel_key = fuel.strip().lower()

	if fuel_key not in factors:
		raise DirectEmissionsError(f"Unknown fuel '{fuel}'.")

	energy_mj = convert_energy(
		source_carrier=fuel_key,
		source_unit=unit,
		source_amount=amount,
		target_carrier=fuel_key,
		target_unit="megajoule",
	)

	fuel_factors = factors[fuel_key]
	emissions = {}
	for gas in ("carbon dioxide, fossil", "methane, fossil", "dinitrogen monoxide"):
		factor = fuel_factors.get(gas)
		if factor is None:
			continue
		emissions[gas] = energy_mj * float(factor)

	return emissions


def reduce_environmental_exchanges(
	activity: dict,
	fuel: str,
	amount: float,
	unit: str,
) -> Dict[str, float]:
	"""
	Reduce biosphere exchange amounts by the calculated emissions.

	Args:
		activity (dict): Activity dict containing exchanges.
		fuel (str): Fuel name (must exist in factors).
		amount (float): Amount of fuel consumed.
		unit (str): Unit of fuel consumed (used for conversion to MJ).
	Returns:
		Dict[str, float]: Emissions that were applied per gas.
	"""
	emissions = calculate_direct_emissions(
		fuel=fuel,
		amount=amount,
		unit=unit,
	)
	if not emissions:
		return {}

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
				exchange["amount"] = current_amount - emission_amount
				applied[gas_key] = emission_amount
				remaining[gas_key] = 0.0
				break  # Move to next exchange once matched

	return applied

