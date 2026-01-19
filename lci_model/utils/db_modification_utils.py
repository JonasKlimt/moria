"""Utility functions for modifying wurst-format LCI databases."""

from typing import Dict, List
import bw2data as bd
import wurst as ws

from lci_model.extract import extract_additional_lcis


def add_exchange_to_activity(
    database: List[Dict],
    activity: Dict,
    producer_activity_name: str,
    producer_reference_product: str,
    producer_location: str,
    amount: float
) -> None:
    """
    Add an exchange to an activity by finding a producer activity by name, reference product, and location.

    Args:
        database (List[Dict]): The database to search for the producer activity.
        activity (Dict): The activity to which the exchange should be added.
        producer_activity_name (str): The name of the producer activity to link.
        producer_reference_product (str): The reference product of the producer activity.
        producer_location (str): The location of the producer activity.
        amount (float): The amount of the exchange.
    Raises:
        ValueError: If the producer activity is not found in the database.
    """
    # Find producer activity by name, reference product, and location
    producer = ws.get_one(
        database,
        ws.equals("name", producer_activity_name),
        ws.equals("reference product", producer_reference_product),
        ws.equals("location", producer_location)
    )
    
    # Raise error if producer not found
    if producer is None:
        raise ValueError(
            f"Producer activity not found in database: "
            f"name='{producer_activity_name}', "
            f"reference product='{producer_reference_product}', "
            f"location='{producer_location}'"
        )

    # Create exchange from producer
    exchange = {
        "name": producer.get("name"),
        "product": producer.get("reference product"),
        "amount": amount,
        "unit": producer.get("unit"),
        "location": producer.get("location"),
        "type": "technosphere",
        "database": producer.get("database"),
        # "code": producer.get("code"),
        # "input": (producer.get("database"), producer.get("code"))
    }

    # Add exchange to activity
    activity.setdefault("exchanges", []).append(exchange)


def create_technosphere_exchange(
    activity: Dict,
    name: str,
    product: str,
    amount: float,
    location: str,
    unit: str
) -> None:
    """
    Create a new technosphere exchange and add it to an activity.

    Args:
        activity (Dict): The activity to modify.
        name (str): The name of the exchange.
        product (str): The product of the exchange.
        amount (float): The amount of the exchange.
        location (str): The location for the exchange.
        unit (str): The unit of the exchange.
    """
    # Create a new exchange
    new_exchange = {
        "name": name,
        "product": product,
        "location": location,
        "amount": amount,
        "unit": unit,
        "type": "technosphere",
    }

    # Add the new exchange to the activity
    activity.setdefault("exchanges", []).append(new_exchange)


def add_market_exchange_from_background(
    bg_db: str,
    activity: Dict,
    exchange: Dict,
    product_name: str,
    amount: float
) -> None:
    """Add a technosphere exchange pointing to a market for the given product in the background DB.

    Prefers providers whose name contains "market" and whose location matches, in order:
    activity location -> exchange location -> GLO -> RoW.
    Raises a ValueError if no provider is found.
    """

    bg = bd.Database(bg_db)

    location_priority: List[str] = []
    act_loc = activity.get("location")
    if act_loc:
        location_priority.append(act_loc)
    exch_loc = exchange.get("location")
    if exch_loc:
        location_priority.append(exch_loc)
    location_priority.extend(["GLO", "RoW"])

    provider = None
    
    # First pass: try to find market datasets at any of the priority locations
    for loc in location_priority:
        for ds in bg:
            if ds.get("reference product") == product_name and ds.get("location") == loc:
                if "market" in ds.get("name", "").lower():
                    provider = ds
                    break
        if provider:
            break
    
    # Second pass: if no market found, accept any provider at priority locations
    if not provider:
        for loc in location_priority:
            for ds in bg:
                if ds.get("reference product") == product_name and ds.get("location") == loc:
                    provider = ds
                    break
            if provider:
                break

    if provider is None:
        raise ValueError(
            f"No provider found in background DB '{bg_db}' for product '{product_name}'"
        )

    new_exchange = {
        "name": provider.get("name"),
        "product": provider.get("reference product"),
        "location": provider.get("location"),
        "amount": amount,
        "unit": provider.get("unit"),
        "type": "technosphere",
        "input": (provider.get("database"), provider.get("code")),
        "database": provider.get("database"),
    }

    activity.setdefault("exchanges", []).append(new_exchange)

