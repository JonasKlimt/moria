"""Load LCI database, check for activity name convention, and standardize to wurst format."""

import contextlib
import io
from pathlib import Path
from typing import Dict, List

import bw2data as bd
from wurst import extract_brightway2_databases

from ..utils.load_utils import load_yaml


CONFIG_DIR = Path(__file__).parent.parent / "config"
STAGE_ALIASES_FILE = CONFIG_DIR / "mineral_dataset_naming_convention.yml"


def _check_db_format(db) -> str:
    """
    Checks if database is in brightway or wurst format.

    Args:
        db: The database object to check. Can be:
            - A string representing a brightway database name
            - A list of dictionaries in wurst format
    Returns:
        str: One of the following format identifiers:
            - "brightway"/"wurst"
    Raises:
        ValueError: If the input format is not recognized as brightway or wurst.
    """
    # 1) brightway: either a bw2 Database instance or a database name string that exists
    if isinstance(db, str):
        if db in bd.databases:
            return "brightway"
        else:
            raise ValueError(f"No such database '{db}' found in the brightway project")

    # 2) wurst format: list of dicts with expected keys
    try:
        if isinstance(db, list) and all(isinstance(act, dict) for act in db):
            # Check for typical wurst keys
            sample = db[:5] if len(db) >= 5 else db
            if not sample:
                raise ValueError("Input database format not recognized as brightway or wurst.")
            
            # Check if activities have required fields
            has_basic_fields = all("name" in act and "location" in act for act in sample)
            has_db_code = all("database" in act and "code" in act for act in sample)
            
            if has_basic_fields and has_db_code:
                # Additionally check if exchanges have input fields with (database, code) tuples
                for act in sample:
                    for exch in act.get("exchanges", [])[:3]:  # Check first 3 exchanges
                        if "input" in exch:
                            input_val = exch["input"]
                            # Input should be a tuple/list with (database, code)
                            if isinstance(input_val, (tuple, list)) and len(input_val) == 2:
                                return "wurst"
                
                # If no exchanges or no input fields found, still accept if has db/code
                return "wurst"
    except Exception:
        pass

    raise ValueError("Input database format not recognized as brightway or wurst.")


def _check_stage_naming_convention(activities: List[Dict]) -> None:
    """Print summary of activities that do or do not contain known stage aliases."""
    config = load_yaml(STAGE_ALIASES_FILE)
    stage_aliases = config.get("stage_aliases", {})

    aliases = [
        str(alias).lower()
        for _, alias_list in stage_aliases.items()
        for alias in alias_list
    ]

    total = len(activities)
    unmatched_names = []

    for activity in activities:
        name = str(activity.get("name", ""))
        activity_lower = name.lower()
        has_stage_alias = any(alias in activity_lower for alias in aliases)

        if not has_stage_alias:
            unmatched_names.append(name)

    matched = total - len(unmatched_names)

    print(f"Matched {matched}/{total} activities to mineral processing stages, except:.")
    for dataset_name in unmatched_names:
        print(f"- {dataset_name}")


def extract_activity_db(db) -> 'List[Dict] | str':
    """
    Standardize database to wurst format.

    Args:
        db: The database object to load. Can be:
            - A brightway2 (bw2 or bw25) Database name string
            - A list of dictionaries in wurst format
    Returns:
        list: The database in wurst format (list of dictionaries).
    Raises:
        ValueError: If the input database format is not recognized as brightway or wurst.
    """

    print("Extracting database from brightway...")
    print("-------------------------------------")

    # Check if the inpu database is in brightway or wurst format
    format_type = _check_db_format(db)
    
    # If brightway, extract activities using wurst's extract_brightway2_databases function
    if format_type == "brightway":
        # To ruppress print output
        redirect = contextlib.redirect_stdout(io.StringIO())
        redirect_stderr = contextlib.redirect_stderr(io.StringIO())

        # extract_brightway2_databases expects a list of database names
        with redirect, redirect_stderr:
            if isinstance(db, str):
                activities = extract_brightway2_databases([db])
            else:
                activities = extract_brightway2_databases(db)

    # No need to transform if already in wurst format
    elif format_type == "wurst":
        activities = db

    # Check if activity names contain stage aliases and print summary
    _check_stage_naming_convention(activities)
    
    return activities, format_type
