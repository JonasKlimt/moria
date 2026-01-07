"""Export modified activity data back to its original format."""

from typing import Dict, List

import bw2data as bd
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


def export(activities, original_format, db_name=None) -> 'List[Dict] | None':
    """
    Export the modified activity data back to its original format.

    Args:
        activities (list): The activity data in wurst format (list of dictionaries).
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
        
        # Write the modified activities back to the brightway database
        write_brightway2_database(activities, db_name)
        return None

    elif original_format == "wurst":
        # Return the activities in wurst format (no conversion needed)
        return activities

    else:
        raise ValueError(
            f"Original format '{original_format}' not recognized. "
            "Must be either 'brightway' or 'wurst'."
        )