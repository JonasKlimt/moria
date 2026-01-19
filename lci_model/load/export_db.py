"""Export modified activity data back to its original format."""

from typing import Dict, List

import bw2data as bd
import wurst as ws
from wurst import write_brightway2_database


def _ensure_categories_field(activities) -> List[Dict]:
    """
    Ensure all activities have a valid categories field as a tuple.
    This is not given when importing Lai et al. (2025)'s database.
    It is necessary because Brightway's indexing expects categories to be iterable.
    
    Args:
        activities (list): List of activity dictionaries in wurst format.
    
    Returns:
        list: Activities with ensured categories field.
    """
    for activity in activities:
        categories = activity.get("categories")
        
        # If categories is None or empty string, convert to empty tuple
        if categories is None or (isinstance(categories, str) and categories.strip() == ""):
            activity["categories"] = ()
        # If it's a string (non-empty), convert to tuple by splitting
        elif isinstance(categories, str):
            activity["categories"] = tuple(c.strip() for c in categories.split(",")) if categories else ()
        # If it's a list, convert to tuple
        elif isinstance(categories, list):
            activity["categories"] = tuple(categories)
        # If it's already a tuple, keep it
        elif not isinstance(categories, tuple):
            try:
                activity["categories"] = tuple(categories)
            except TypeError:
                activity["categories"] = ()
    
    return activities


def _check_db_and_code_fields(activities: List[Dict], db_name: str) -> List[Dict]:
    """
    Ensure all activities have valid database and code fields.

    Args:
        activities (list): List of activity dictionaries in wurst format.
        db_name (str): The brightway2 database name to assign to activities missing it.
    Returns:
        list: Activities with ensured database and code fields.
    """
    for activity in activities:
        # Ensure 'database' field is present
        if "database" not in activity or not activity["database"]:
            activity["database"] = db_name
        
        # Ensure 'code' field is present
        if "code" not in activity or not activity["code"]:
            # Generate a unique code if missing (e.g., using the activity name)
            activity["code"] = ws.filesystem.get_uuid()
    
    return activities


def _find_input_values(activities: List[Dict], bg_db: str) -> List[Dict]:
    """
    Ensure all exchanges have valid input fields and are connected to background databases.
    TODO: Handle biosphere databases as well.
    
    Args:
        activities (list): List of activity dictionaries in wurst format.
        bg_db (str): The brightway2 background database name.
    Returns:
        list: Activities with ensured input fields in exchanges.
    """
    bg_db_obj = bd.Database(bg_db)
    
    # Build a lookup index: (name, reference_product, location) -> (database, code)
    # This avoids O(n*m) nested loops when searching through 25,000+ activities
    lookup_index = {}
    for act in bg_db_obj:
        key = (act['name'], act['reference product'], act['location'])
        lookup_index[key] = (act['database'], act['code'])

    for activity in activities:
        for exchange in activity.get("exchanges", []):
            # If exchange already has an input field, skip
            if "input" in exchange:
                continue

            # Validate required lookup keys; raise early if missing
            name = exchange.get("name")
            ref_product = exchange.get("product")
            location = exchange.get("location")
            missing = [
                key for key, val in (
                    ("name", name),
                    ("product", ref_product),
                    ("location", location),
                )
                if not val
            ]
            if missing:
                raise ValueError(
                    "Exchange missing required fields "
                    f"{missing} in activity '{activity.get('name', 'unknown')}' "
                    f"({activity.get('database', '?')}:{activity.get('code', '?')}). "
                    f"Exchange: {exchange}"
                )

            # Look up using the indexed dictionary instead of iterating through all activities
            key = (name, ref_product, location)
            if key in lookup_index:
                exchange['input'] = lookup_index[key]

    return activities


def export(activities: List[Dict], bg_db: str, original_format: str, db_name: str = None) -> 'List[Dict] | None':
    """
    Export the modified activity data back to its original format.

    Args:
        activities (list): The activity data in wurst format (list of dictionaries).
        bg_db (str): The brightway2 background database name.
        original_format (str): The original format of the input database.
            Must be either "brightway" or "wurst".
        db_name (str, optional): The name of the brightway database to export to.
            Required if original_format is "brightway". Defaults to None.

    Returns:
        list or None: If original_format is "wurst", returns the activities list.
                      If original_format is "brightway", returns None (data is written to Brightway).

    Raises:
        ValueError: If original_format is "brightway" but db_name is not provided.
        ValueError: If the original_format is not recognized as "brightway" or "wurst".
    """
    if original_format == "brightway":
        if db_name is None:
            raise ValueError(
                "db_name is required when exporting to brightway format. "
                "Provide the name of the brightway database to write to."
            )
        # Check if database already exists and delete it
        if db_name in bd.databases:
            print(f"Database '{db_name}' already exists. Overwriting...")
            del bd.databases[db_name]
        else:
            print(f"Creating new database '{db_name}'.")
        
        # Ensure all activities have valid categories before writing
        activities = _ensure_categories_field(activities)

        # Ensure all activities have valid database and code values 
        activities = _check_db_and_code_fields(activities, db_name)

        # Ensure all exchanges have valid input fields and are connceted to background databases
        activities = _find_input_values(activities, bg_db)

        # Write the modified activities back to the brightway database
        write_brightway2_database(activities, db_name) # TODO: change for write_brightway25_database when wurst is fixed. Package should handle both.
        return None

    elif original_format == "wurst":
        # Return the activities in wurst format (to be done)
        return activities

    else:
        raise ValueError(
            f"Original format '{original_format}' not recognized. "
            "Must be either 'brightway' or 'wurst'."
        )