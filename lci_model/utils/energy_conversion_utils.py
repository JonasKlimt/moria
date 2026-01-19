"""Utility functions for energy conversion when switching energy carriers."""

from typing import Dict


# --- Energy densities expressed in kWh per unit ---
ENERGY_DENSITIES_KWH: Dict[str, Dict[str, float]] = {
    "diesel": {
        "liter": 9.8,       # kWh per liter
        "kilogram": 11.8          # kWh per kg
    },
    "electricity": {
        "kilowatt hour": 1.0
    },
    "hydrogen": {
        "kilogram": 33.33         # kWh per kg (LHV)
    },
    "coal": {
        "kilogram": 7.0           # kWh per kg (typical bituminous coal)
    }
}


class EnergyConversionError(Exception):
    pass


def to_energy_kwh(carrier: str, unit: str, amount: float) -> float:
    """
    Converts a carrier + unit + amount into energy (kWh).
    """
    try:
        density = ENERGY_DENSITIES_KWH[carrier][unit]
    except KeyError:
        raise EnergyConversionError(
            f"Unsupported carrier/unit combination: {carrier} [{unit}]"
        )

    return amount * density


def from_energy_kwh(
    energy_kwh: float,
    target_carrier: str,
    target_unit: str
) -> float:
    """
    Converts energy (kWh) into a target carrier + unit.
    """
    try:
        density = ENERGY_DENSITIES_KWH[target_carrier][target_unit]
    except KeyError:
        raise EnergyConversionError(
            f"Unsupported target carrier/unit combination: "
            f"{target_carrier} [{target_unit}]"
        )

    return energy_kwh / density


def convert_energy(
    source_carrier: str,
    source_unit: str,
    source_amount: float,
    target_carrier: str,
    target_unit: str
) -> float:
    """
    High-level conversion function.
    """
    energy_kwh = to_energy_kwh(
        source_carrier,
        source_unit,
        source_amount
    )

    return from_energy_kwh(
        energy_kwh,
        target_carrier,
        target_unit
    )
