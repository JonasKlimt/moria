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
    #TODO: add coke if necessary
    # differentiate between exchange name "coke" and "coke, coal" etc...
    "hydrogen": {
        "kilogram": 8.0
    }
}


def to_oxygen_removed_kg(
    reductant: str,
    unit: str,
    amount: float
) -> float:
    """
    Converts a reductant amount to kg of oxygen removed.
    """
    try:
        factor = OXYGEN_REMOVAL_FACTORS[reductant][unit]
    except KeyError:
        raise ReductantConversionError(
            f"Unsupported reductant/unit combination: {reductant} [{unit}]"
        )

    return amount * factor


def from_oxygen_removed_kg(
    oxygen_removed_kg: float,
    target_reductant: str,
    target_unit: str
) -> float:
    """
    Converts kg of oxygen removed to a target reductant amount.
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
    """
    oxygen_removed = to_oxygen_removed_kg(
        source_reductant,
        source_unit,
        source_amount
    )

    return from_oxygen_removed_kg(
        oxygen_removed,
        target_reductant,
        target_unit
    )
