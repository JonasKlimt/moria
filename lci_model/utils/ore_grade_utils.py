"""Utility functions for calculating the changes in exchange amounts based on ore grade changes."""

def calculate_ore_grade_scaling(a, b, parameter_value, parameter_default_value):
    """Calculate the relative change in energy demand based on the ore grade change using the equation: energy = a * (ore grade ^ b).
    The exchange amounts are then scaled by this relative change to reflect the change in energy demand due to ore grade changes."""
    
    parameter_default_value = parameter_default_value * 100  # Convert from fraction to percentage
    parameter_value = parameter_value * 100  # Convert from fraction to percentage

    if parameter_default_value not in (None, 0):
            E_default = a * (parameter_default_value ** b)
            E_scenario = a * (parameter_value ** b)
            relative_change = E_scenario / E_default
    else:
        relative_change = 1.0  # Default to no change if default value is missing or zero
        print("Default ore grade value is missing or zero, cannot calculate ore grade change.")

    return relative_change