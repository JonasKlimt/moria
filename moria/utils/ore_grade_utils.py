"""Scale exchange amounts with the ore-grade-driven change in energy demand.

Input is the relation coefficients and the scenario and default ore grades from the ore-grade
handlers; output is the relative scaling factor for an exchange amount.
"""

from math import isnan


def calculate_ore_grade_scaling(
    a: float,
    b: float,
    parameter_value: float,
    parameter_default_value: float | None,
) -> float:
    """
    Calculate scaling of exchange amounts from ore-grade-driven energy demand.

    The underlying relation is:
    energy = a * (ore_grade ** b)

    Args:
        a (float): Coefficient in the ore-grade energy relation.
        b (float): Exponent in the ore-grade energy relation.
        parameter_value (float): Scenario ore grade as fraction (for example, 0.01 for 1%).
        parameter_default_value (float | None): Default ore grade as fraction.
            If None, 0, or NaN, a neutral scaling factor is returned.

    Returns:
        float: Relative change factor E_scenario / E_default. Returns 1.0 when
            the default ore grade is missing, zero, or NaN.
    """
    if (
        parameter_default_value is None
        or parameter_default_value == 0
        or isnan(float(parameter_default_value))
    ):
        print("Default ore grade value is missing, cannot calculate ore grade change.")
        return 1.0

    # Convert from fraction to percentage as expected by the ore-grade relation.
    parameter_default_percent = parameter_default_value * 100
    parameter_percent = parameter_value * 100

    energy_default = a * (parameter_default_percent**b)
    energy_scenario = a * (parameter_percent**b)
    return energy_scenario / energy_default
