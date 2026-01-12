"""Utility functions for modifying wurst-format LCI databases."""

from typing import Dict, List, Optional
import wurst as ws


def find_producer_activity(
    database: List[Dict],
    product_name: str,
    location: str
) -> Optional[Dict]:
    """
    Find a producer activity in the database by product name and location.
    
    Tries multiple location fallbacks: specific location → GLO → RoW.
    
    Args:
        database (List[Dict]): The complete database in wurst format.
        product_name (str): The reference product name to search for.
        location (str): The preferred location to search for.
    
    Returns:
        Optional[Dict]: The producer activity if found, None otherwise.
    """
    # First try with specific location
    producer = ws.get_one(
        database,
        ws.equals("reference product", product_name),
        ws.equals("location", location)
    )
    
    # If not found with specific location, try GLO
    if producer is None and location != "GLO":
        producer = ws.get_one(
            database,
            ws.equals("reference product", product_name),
            ws.equals("location", "GLO")
        )
    
    # If still not found, try RoW (Rest of World)
    if producer is None and location not in ["GLO", "RoW"]:
        producer = ws.get_one(
            database,
            ws.equals("reference product", product_name),
            ws.equals("location", "RoW")
        )
    
    return producer


def find_producer_activity_by_name(
    database: List[Dict],
    activity_name: str,
    location: str
) -> Optional[Dict]:
    """
    Find a producer activity in the database by activity name and location.
    
    Tries multiple location fallbacks: specific location → GLO → RoW.
    
    Args:
        database (List[Dict]): The complete database in wurst format.
        activity_name (str): The activity name to search for.
        location (str): The preferred location to search for.
    
    Returns:
        Optional[Dict]: The producer activity if found, None otherwise.
    """
    # First try with specific location
    producer = ws.get_one(
        database,
        ws.equals("name", activity_name),
        ws.equals("location", location)
    )
    
    # If not found with specific location, try GLO
    if producer is None and location != "GLO":
        producer = ws.get_one(
            database,
            ws.equals("name", activity_name),
            ws.equals("location", "GLO")
        )
    
    # If still not found, try RoW (Rest of World)
    if producer is None and location not in ["GLO", "RoW"]:
        producer = ws.get_one(
            database,
            ws.equals("name", activity_name),
            ws.equals("location", "RoW")
        )
    
    return producer


def exchange_exists(
    activity: Dict,
    producer_name: str,
    product_name: str,
    exchange_type: str
) -> bool:
    """
    Check if an exchange already exists in an activity.
    
    Args:
        activity (Dict): The activity to check.
        producer_name (str): The name of the producer activity.
        product_name (str): The reference product name.
        exchange_type (str): The type of exchange ("technosphere" or "biosphere").
    
    Returns:
        bool: True if the exchange already exists, False otherwise.
    """
    for existing_exchange in activity.get("exchanges", []):
        if (existing_exchange.get("name") == producer_name and
            existing_exchange.get("product") == product_name and
            existing_exchange.get("type") == exchange_type):
            return True
    return False


def create_exchange(
    producer: Dict,
    product_name: str,
    amount: float,
    unit: Optional[str],
    exchange_type: str
) -> Dict:
    """
    Create a new exchange dictionary from a producer activity.
    
    Args:
        producer (Dict): The producer activity that provides the exchange.
        product_name (str): The reference product name.
        amount (float): The amount of the exchange.
        unit (Optional[str]): The unit of the exchange. If None, uses producer's unit.
        exchange_type (str): Type of exchange ("technosphere" or "biosphere").
    
    Returns:
        Dict: The new exchange dictionary.
    """
    return {
        "name": producer.get("name"),
        "product": product_name,
        "amount": amount,
        "unit": unit or producer.get("unit"),
        "location": producer.get("location"),
        "type": exchange_type,
        "database": producer.get("database"),
    }


def add_exchange_to_activity(
    database: List[Dict],
    activity: Dict,
    producer_activity_name: str,
    amount: float = 1.0,
    unit: Optional[str] = None,
    location: Optional[str] = None,
    exchange_type: str = "technosphere"
) -> bool:
    """
    Add a new exchange to an activity by searching for a producer activity by name.
    
    Uses wurst library functions to search for the producer activity and link the exchange.
    Checks if the exchange already exists before adding to avoid duplicates.
    
    Args:
        database (List[Dict]): The complete database in wurst format (list of activity dicts).
        activity (Dict): The activity to which the exchange should be added.
        producer_activity_name (str): The name of the producer activity to link (e.g., "market for electricity, high voltage").
        amount (float): The amount of the exchange. Default is 1.0.
        unit (Optional[str]): The unit of the exchange. If None, uses the producer's unit.
        location (Optional[str]): The location to search for. If None, tries to match activity location or uses GLO.
        exchange_type (str): Type of exchange ("technosphere" or "biosphere"). Default is "technosphere".
    
    Returns:
        bool: True if exchange was added, False if it already existed or producer not found.
    
    Example:
        >>> add_exchange_to_activity(
        ...     database=db,
        ...     activity=my_activity,
        ...     producer_activity_name="market for electricity, high voltage",
        ...     amount=10.5,
        ...     unit="kilowatt hour"
        ... )
    """
    # Determine location to search for
    search_location = location or activity.get("location", "GLO")
    
    # Search for producer activity in the database by name
    producer = find_producer_activity_by_name(database, producer_activity_name, search_location)
    
    # If producer not found, return False
    if producer is None:
        print(f"Warning: Could not find producer activity '{producer_activity_name}' in location '{search_location}', GLO, or RoW")
        return False
    
    # Get the product name from the producer activity
    product_name = producer.get("reference product")
    
    # Check if exchange already exists in the activity
    if exchange_exists(activity, producer.get("name"), product_name, exchange_type):
        return False
    
    # Create the new exchange
    new_exchange = create_exchange(producer, product_name, amount, unit, exchange_type)
    
    # Use wurst linking to properly link the exchange
    ## currently this is not working because it is not part of the imported library, but according to documentation should be there ##
    # ws.link_internal([new_exchange], database) # TODO: add this in some kind of form
    
    # Add the exchange to the activity
    activity.setdefault("exchanges", []).append(new_exchange)
    
    return True


# TODO: adapt location of all excahnges to activity location if possible
# Where should this matching happen?
# Is there a generic wurst/premise fucntion for this for the whole db?