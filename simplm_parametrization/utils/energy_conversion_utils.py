"""Utility functions for energy conversion when switching energy carriers."""

from typing import Dict


# --- Assumed energy densities expressed in kWh per unit ---
ENERGY_DENSITIES_KWH: Dict[str, Dict[str, float]] = {
    "diesel": {
        "liter": 9.8,             # kWh per liter
        "kilogram": 11.8,         # kWh per kg
        "megajoule": 0.27778      # kWh per MJ
    },
    "electricity": {
        "kilowatt hour": 1.0,
        "megajoule": 0.27778      # kWh per MJ
    },
    "hydrogen": {
        "kilogram": 33.33         # kWh per kg (LHV)
    },
    "coal": {
        "kilogram": 7.0,          # kWh per kg (typical bituminous coal)
        "megajoule": 0.19444      # kWh per MJ
    },
    "coke": {
        "kilogram": 7.5,          # kWh per kg (typical coke)
        "megajoule": 0.20833      # kWh per MJ
    },
    "liquefied petroleum gas": {
        "liter": 6.9,             # kWh per liter
        "kilogram": 12.8,         # kWh per kg
        "megajoule": 0.27778      # kWh per MJ
    },
    "light fuel oil": {
        "liter": 10.0,            # kWh per liter
        "kilogram": 11.5,         # kWh per kg
        "megajoule": 0.27778      # kWh per MJ
    },
    "heavy fuel oil": {
        "liter": 11.0,            # kWh per liter
        "kilogram": 12.0,         # kWh per kg
        "megajoule": 0.27778      # kWh per MJ
    },
    "natural gas": {
        "cubic meter": 10.5,      # kWh per cubic meter
        "megajoule": 0.27778      # kWh per MJ
    }
}


class EnergyConversionError(Exception):
    pass


def infer_carrier_from_source_product(
    source_product: str,
    raise_on_missing: bool = True
) -> str | None:
    """Infer an energy carrier key from a source product string.

    The returned value is one of the keys in ENERGY_DENSITIES_KWH when a
    case-insensitive substring match is found (e.g., "market for electricity"
    -> "electricity"). To avoid ambiguous short matches, longer carrier names
    are checked first.

    Args:
        source_product (str): Product string to inspect.
        raise_on_missing (bool): If True, raise EnergyConversionError when no
            carrier can be inferred. If False, return None.
    Returns:
        str | None: Matched carrier key or None when no match is found.
    Raises:
        EnergyConversionError: If raise_on_missing=True and no carrier matches.
    """
    product_lower = (source_product or "").lower()

    for carrier in sorted(ENERGY_DENSITIES_KWH.keys(), key=len, reverse=True):
        if carrier in product_lower:
            return carrier

    if raise_on_missing:
        raise EnergyConversionError(
            f"No supported carrier found in source product: '{source_product}'"
        )

    return None


def _to_energy_kwh(
        carrier: str,
        unit: str,
        amount: float
    ) -> float:
    """
    Converts a carrier + unit + amount into energy (kWh).

    Args:
        carrier (str): The energy carrier (e.g., "diesel", "electricity").
        unit (str): The unit of the carrier (e.g., "liter", "kilowatt hour").
        amount (float): The amount of the carrier in the specified unit.
    Returns:
        float: The equivalent energy in kWh.
    Raises:
        EnergyConversionError: If the carrier/unit combination is unsupported.
    """
    try:
        density = ENERGY_DENSITIES_KWH[carrier][unit]
    except KeyError:
        raise EnergyConversionError(
            f"Unsupported carrier/unit combination: {carrier} [{unit}]"
        )

    return amount * density


def _from_energy_kwh(
    energy_kwh: float,
    target_carrier: str,
    target_unit: str
) -> float:
    """
    Converts energy (kWh) into a target carrier + unit.

    Args:
        energy_kwh (float): The amount of energy in kWh.
        target_carrier (str): The target energy carrier (e.g., "diesel", "electricity").
        target_unit (str): The target unit of the carrier (e.g., "liter", "kilowatt hour").
    Returns:
        float: The equivalent amount of the target carrier in the specified unit.
    Raises:
        EnergyConversionError: If the target carrier/unit combination is unsupported.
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

    Args:
        source_carrier (str): The source energy carrier.
        source_unit (str): The unit of the source carrier.
        source_amount (float): The amount of the source carrier.
        target_carrier (str): The target energy carrier.
        target_unit (str): The unit of the target carrier.
    Returns:
        float: The equivalent amount of the target carrier in the specified unit.
    Raises:
        EnergyConversionError: If any carrier/unit combination is unsupported.
    """
    energy_kwh = _to_energy_kwh(
        source_carrier,
        source_unit,
        source_amount
    )

    return _from_energy_kwh(
        energy_kwh,
        target_carrier,
        target_unit
    )
