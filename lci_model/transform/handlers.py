"""
Parameter handler functions to modify activity exchanges based on parameter values.
Each function corresponds to a specific parameter and implements the logic to adjust
the exchange amount accordingly.
"""

# Dictionary to hold all parameter handlers, i.e., parameter names mapped to their functions
PARAMETER_HANDLERS = {}

# Decorator to register a parameter handler function. This adds the function to the PARAMETER_HANDLERS dictionary.
def register_handler(parameter) -> 'function':
    def decorator(func):
        PARAMETER_HANDLERS[parameter] = func
        return func
    return decorator

@register_handler("parameter 1")
def apply_parameter_1(activity, exchange, parameter_value) -> float:
    return 0 # placeholder implementation to run tests

@register_handler("parameter 2")
def apply_parameter_2(activity, exchange, parameter_value) -> float:
    return 0 # placeholder implementation to run tests