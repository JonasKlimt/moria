""""Utility functions for converting reductant quantities to oxygen removal capabilities."""

from typing import Dict


class ReductantConversionError(Exception):
    pass


# Oxygen removal capability (kg O removed per unit)
# Simple assumptions based on ChatGPT suggestions, TODO: Update with literature values + add descriptions
OXYGEN_REMOVAL_FACTORS: Dict[str, Dict[str, float]] = {
    "coal": {
        "kilogram": 1.105,  # 0.85 C × 1.3 kg O/kg C
    },
    "coke": {
        "kilogram": 1.17,  # 0.90 C × 1.3 kg O/kg C (higher C content than coal)
    },
    "hydrogen": {
        "kilogram": 8.0
    }
}


def _to_oxygen_removed_kg(
    reductant: str,
    unit: str,
    amount: float
) -> float:
    """
    Converts a reductant amount to kg of oxygen removed.

    Args:
        reductant (str): The reductant type (e.g., "coal", "hydrogen").
        unit (str): The unit of the reductant (e.g., "kilogram").
        amount (float): The amount of the reductant in the specified unit.
    Returns:
        float: The equivalent amount of oxygen removed in kg.
    Raises:
        ReductantConversionError: If the reductant/unit combination is unsupported.
    """
    try:
        factor = OXYGEN_REMOVAL_FACTORS[reductant][unit]
    except KeyError:
        raise ReductantConversionError(
            f"Unsupported reductant/unit combination: {reductant} [{unit}]"
        )

    return amount * factor


def _from_oxygen_removed_kg(
    oxygen_removed_kg: float,
    target_reductant: str,
    target_unit: str
) -> float:
    """
    Converts kg of oxygen removed to a target reductant amount.

    Args:
        oxygen_removed_kg (float): The amount of oxygen removed in kg.
        target_reductant (str): The target reductant type (e.g., "coal", "hydrogen").
        target_unit (str): The unit of the target reductant (e.g., "kilogram").
    Returns:
        float: The equivalent amount of the target reductant in the specified unit.
    Raises:
        ReductantConversionError: If the target reductant/unit combination is unsupported.
    """
    try:
        factor = OXYGEN_REMOVAL_FACTORS[target_reductant][target_unit]
    except KeyError:
        raise ReductantConversionError(
            f"Unsupported target reductant/unit combination: "
            f"{target_reductant} [{target_unit}]"
        )

    return oxygen_removed_kg / factor


def convert_reductant(
    source_reductant: str,
    source_unit: str,
    source_amount: float,
    target_reductant: str,
    target_unit: str
) -> float:
    """
    High-level reductant substitution function.

    Args:
        source_reductant (str): The source reductant type (e.g., "coal", "hydrogen").
        source_unit (str): The unit of the source reductant (e.g., "kilogram").
        source_amount (float): The amount of the source reductant in the specified unit.
        target_reductant (str): The target reductant type (e.g., "coal", "hydrogen").
        target_unit (str): The unit of the target reductant (e.g., "kilogram").
    Returns:
        float: The equivalent amount of the target reductant in the specified unit.
    """
    oxygen_removed = _to_oxygen_removed_kg(
        source_reductant,
        source_unit,
        source_amount
    )

    return _from_oxygen_removed_kg(
        oxygen_removed,
        target_reductant,
        target_unit
    )
