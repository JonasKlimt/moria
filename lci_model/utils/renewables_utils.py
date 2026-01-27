"""Utility functions for renewable energy calculations."""

# TODO: check if peak watts should be considered here? See bg_db entries. Or is this simplification acceptable?

def renewable_energy_production(
    electricity_consumed_kwh: float,
    battery_roundtrip_efficiency: float = 0.9,
    inverter_efficiency: float = 0.95
    ) -> float:
    """
    Calculates renewable electricity production required [kWh] based on consumed electricity.

    Args:
        electricity_consumed_kwh (float): Electricity consumed [kWh].
        battery_roundtrip_efficiency (float): Battery roundtrip efficiency (0-1).
            Assumed to be 0.9 by default.
        inverter_efficiency (float): Inverter efficiency (0-1).
            Assumed to be 0.95 by default.
    Returns:    
        float: Renewable electricity production required [kWh].
    """
    return electricity_consumed_kwh / (
        battery_roundtrip_efficiency * inverter_efficiency
    )


def battery_capacity_required(
    electricity_consumed_kwh: float ,
    battery_roundtrip_efficiency: float = 0.9,
    depth_of_discharge: float = 0.8,
    lifetime_cycles: int = 3500
    ) -> float:
    """
    Calculates allocated battery energy capacity [kWh]
    per amount of electricity consumed.

    Args:
        electricity_consumed_kwh (float): Electricity consumed [kWh].
        battery_roundtrip_efficiency (float): Battery roundtrip efficiency (0-1).
            Assumed to be 0.9 by default.
        depth_of_discharge (float): Depth of discharge (0-1).
            Assumed to be 0.8 by default.
        lifetime_cycles (int): Equivalent full cycles over battery lifetime.
            Assumed to be 3500 by default.
    """
    return electricity_consumed_kwh / (
        battery_roundtrip_efficiency *
        depth_of_discharge *
        lifetime_cycles
    )


def adjust_battery_exchange_amount(exchange: dict, battery_capacity_kwh: float) -> None:
    """Adjust a battery exchange (kg) to match a required energy capacity (kWh).

    Only updates exchanges with unit "kilogram" and names containing a known chemistry
    (LFP or NMC811). Energy densities are taken from ecoinvent specific energies.

    Args:
        exchange (dict): The exchange dictionary to adjust (mutated in place).
        battery_capacity_kwh (float): Required battery energy capacity in kWh.
    """
    if exchange.get("unit") != "kilogram":
        return

    name = exchange.get("name", "")
    # Specific energy in kWh/kg by chemistry
    specific_energy = None
    if "LFP" in name:
        specific_energy = 0.159
    elif "NMC811" in name:
        specific_energy = 0.209

    if specific_energy:
        exchange["amount"] = battery_capacity_kwh / specific_energy

