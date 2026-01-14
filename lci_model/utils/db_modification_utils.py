"""Utility functions for modifying wurst-format LCI databases."""

from typing import Dict, List
import wurst as ws


def add_exchange_to_activity(
    database: List[Dict],
    activity: Dict,
    producer_activity_name: str,
    amount: float
) -> None:
    """
    Add an exchange to an activity by finding a producer activity by name.
    
    Args:
        database (List[Dict]): The complete database in wurst format.
        activity (Dict): The activity to which the exchange should be added.
        producer_activity_name (str): The name of the producer activity to link.
        amount (float): The amount of the exchange.
    """
    # Find producer activity by name
    producer = ws.get_one(database, ws.equals("name", producer_activity_name))
    
    if producer is None:
        raise ValueError(f"Producer activity '{producer_activity_name}' not found in database")
    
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
    activity.setdefault("exchanges", []).append(new_exchange)
