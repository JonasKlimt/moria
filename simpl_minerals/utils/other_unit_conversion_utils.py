"""Convert amounts of a substance between units via its density.

Input is a substance, an amount and two units from a parameter handler; output is the amount
in the target unit. The densities are defined in this module; to support another substance,
add an entry to MASS_PER_UNIT.
"""

# --- Water density expressed in kg per cubic meter ---
WATER_DENSITY = 1000.0

# --- Mass in kg of one unit of each substance ---
MASS_PER_UNIT: dict[str, dict[str, float]] = {
    "water": {"kilogram": 1.0, "cubic meter": WATER_DENSITY},
}


class UnitConversionError(ValueError):
    """Raised when a substance or unit is not supported for unit conversion."""


def convert_unit(substance: str, amount: float, from_unit: str | None, to_unit: str) -> float:
    """Convert an amount of a substance from one unit to another.

    Args:
        substance: Substance to convert, a key of MASS_PER_UNIT (e.g., "water").
        amount: Amount of the substance in from_unit.
        from_unit: Unit of the amount (e.g., "cubic meter").
        to_unit: Unit to convert to (e.g., "kilogram").

    Returns:
        The amount in to_unit.

    Raises:
        UnitConversionError: If the substance or one of the units is unsupported.
    """
    mass_per_unit = MASS_PER_UNIT.get(substance)
    if mass_per_unit is None:
        raise UnitConversionError(f"Unsupported substance for unit conversion: '{substance}'.")
    if from_unit not in mass_per_unit or to_unit not in mass_per_unit:
        raise UnitConversionError(f"Cannot convert {substance} from '{from_unit}' to '{to_unit}'.")
    return amount * mass_per_unit[from_unit] / mass_per_unit[to_unit]
