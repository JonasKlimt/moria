"""Resolve the effective value a handler receives from a scenario value and its default.

Input is the scenario value and default of one parameter entry; output is the value to pass
to the handler, or None when the parameter is inactive.
"""

from typing import Any

import pandas as pd


def resolve_parameter_value(
    parameter_name: str,
    value: Any,
    default: Any | None,
    relative_to_default: bool,
    warn: bool = True,
) -> float | None:
    """
    Return the value a parameter handler should be called with, or None when inactive.

    The input inventories are assumed to already embody the default state. For parameters
    defined relative to that default (Excel input), the handler receives
    ``value - default``. A blank default counts as 0. Scenario values below the default
    are clipped (no change). Parameters that use the default themselves (e.g., ore grade
    handlers) and absolute inputs (IAM) keep the raw value.

    Args:
        parameter_name (str): Parameter name, used for handler lookup and warnings.
        value (Any): Scenario value; blank/NaN/zero means inactive.
        default (Any | None): Default value; blank/NaN counts as 0.
        relative_to_default (bool): Whether the input is defined relative to the default.
        warn (bool): Print a warning when a value below the default is clipped.

    Returns:
        float | None: Effective parameter value, or None when the parameter is inactive.
    """
    # Imported lazily because handlers import from utils.
    from ..transform.handlers import DEFAULT_BASED_PARAMETERS

    if value is None or pd.isna(value) or value == 0:
        return None

    if not relative_to_default or parameter_name in DEFAULT_BASED_PARAMETERS:
        return float(value)

    default_value = 0.0 if default is None or pd.isna(default) else float(default)
    delta = float(value) - default_value

    if delta < 0:
        if warn:
            print(
                f'Warning: Parameter "{parameter_name}" has scenario value {value} below its '
                f"default {default_value}. Values below the default are not supported; "
                "the parameter is not applied."
            )
        return None
    if delta == 0:
        return None
    return delta
