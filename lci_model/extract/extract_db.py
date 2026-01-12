"""Load LCI database, check for activity name convention, and standardize to wurst format."""

from typing import Dict, List

import bw2data as bd
from wurst import extract_brightway2_databases

def extract_activity_db(db) -> 'List[Dict] | str':
    """
    Standardize database to wurst format.

    Args:
        db: The database object to load. Can be:
            - A brightway2 (bw2) Database name string
                TODO: add handling of bw25 format
            - A list of dictionaries in wurst format
    Returns:
        list: The database in wurst format (list of dictionaries).
    Raises:
        ValueError: If the input database format is not recognized as brightway or wurst.
    """
    format_type = check_db_format(db)
    
    if format_type == "brightway":
        # extract_brightway2_databases expects a list of database names
        if isinstance(db, str):
            activities = extract_brightway2_databases([db])
        else:
            activities = extract_brightway2_databases(db)

        # TODO: change this into better approach (see extract_parameter_lcis.ipynb)
        # This needs to work regardless of the input as ws or bw format
        additional_activities= extract_brightway2_databases("additional_inventories")
        activities = activities + additional_activities

    elif format_type == "wurst":
        activities = db
    else:
        raise ValueError("Input database format not recognized as brightway or wurst.")
    
    return activities, format_type


def check_db_format(db) -> str:
    """
    Checks if database is in brightway or wurst format.

    Args:
        db: The database object to check. Can be:
            - A string representing a brightway database name
            - A list of dictionaries in wurst format
    Returns:
        str: One of the following format identifiers:
            - "brightway"/"wurst"/"unknown"
    Raises:
        No exceptions are raised. Invalid formats return "unknown".
    """
    # 1) brightway: either a bw2 Database instance or a database name string that exists
    try:
        if db in bd.databases:
            return "brightway"
    except Exception:
        pass

    # 2) wurst format: list of dicts with expected keys
    try:
        if isinstance(db, list) and all(isinstance(act, dict) for act in db):
            # Check for typical wurst keys # TODO: improve check
            if all("name" in act and "location" in act for act in db[:5]):
                return "wurst"
    except Exception:
        pass

    return "unknown"

# TODO: add check for inventory name convention
# should only give back warning message indicating how many activities do not follow convention
# and list the names of those activities
# maybe situated above load function as names will be checked after converting to wurst format
