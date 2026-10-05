"""Convert substance amounts via molar mass ratios.

Input is a substance pair and an amount from a parameter handler; output is the equivalent
amount of the other substance. The molar masses are defined in this module.
"""

# --- Molar masses expressed in kg per kmol ---
MOLAR_MASSES_KG_PER_KMOL: dict[str, float] = {
    "carbon": 12.0,
    "carbon monoxide": 28.0,
    "carbon dioxide": 44.0,
}


class MolConversionError(Exception):
    """Raised when a substance has no known molar mass."""


def convert_mol(
    convert_from: str,
    convert_to: str,
    amount_convert_from: float,
) -> float:
    """
    Convert an amount of one substance to the equivalent amount of another
    substance via their molar mass ratio.

    Args:
        convert_from (str): Substance the amount is expressed in (e.g., "carbon dioxide").
        convert_to (str): Substance to convert the amount to (e.g., "carbon monoxide").
        amount_convert_from (float): Amount of convert_from (kg).
    Returns:
        float: Equivalent amount of convert_to (kg).
    Raises:
        MolConversionError: If either substance is unknown.
    """
    try:
        kg_kmol_from = MOLAR_MASSES_KG_PER_KMOL[convert_from.strip().lower()]
    except KeyError:
        raise MolConversionError(f"Unknown substance '{convert_from}'.")

    try:
        kg_kmol_to = MOLAR_MASSES_KG_PER_KMOL[convert_to.strip().lower()]
    except KeyError:
        raise MolConversionError(f"Unknown substance '{convert_to}'.")

    # mass_to = (mass_from / M_from) * M_to: same number of moles, other molar mass
    return amount_convert_from * (kg_kmol_to / kg_kmol_from)
