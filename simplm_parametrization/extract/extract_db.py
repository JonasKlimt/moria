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
    Return the recognized input database format.

    Supported formats:
    - "brightway": database name as string and present in the active Brightway project.
    - "wurst": non-empty list of activity dictionaries, where for the first five
      activities the ``exchanges`` field is a list of exchange dictionaries.

    Args:
        db: Database object to validate.

    Returns:
        str: Either "brightway" or "wurst".

    Raises:
        ValueError: If the input does not match a supported format.
    """

    # brightway databases given as a string (database name)
    if isinstance(db, str):
        if db in bd.databases:
            return "brightway"
        else:
            raise ValueError(f"No database named '{db}' found in the brightway project")

    # wurst is a list of dictionaries (activities) with exchanges of activities also being a list of dictionaries
    if isinstance(db, list) and db and all(isinstance(act, dict) for act in db):
        sample = db[:5]
        has_valid_exchanges = all(
            isinstance(act.get("exchanges"), list)
            and all(isinstance(exch, dict) for exch in act.get("exchanges", []))
            for act in sample
        )

        if has_valid_exchanges:
            return "wurst"

    raise ValueError("Input database format not recognized as brightway or wurst.")


def _check_stage_naming_convention(activities: List[Dict]) -> None:
    """
    Print a summary of activities matched to known mineral processing stage aliases.

    Stage aliases are loaded from the YAML naming convention config file. For each
    activity, the name is checked against all known stage aliases (case-insensitive).
    Activities whose names do not contain any alias are listed explicitly.

    Args:
        activities (List[Dict]): The database in wurst format (list of activity dicts).

    Returns:
        None: Results are printed to stdout.
    """
    # TODO: add RM name check to logic

    # Load stage aliases from config file
    config = load_yaml(STAGE_ALIASES_FILE)
    stage_aliases = config.get("stage_aliases", {})

    aliases = [
        str(alias).lower()
        for _, alias_list in stage_aliases.items()
        for alias in alias_list
    ]

    total = len(activities)
    unmatched_names = []

    # Check if activity names contain any of the stage aliases
    for activity in activities:
        name = str(activity.get("name", ""))
        activity_lower = name.lower()
        has_stage_alias = any(alias in activity_lower for alias in aliases)

        if not has_stage_alias:
            unmatched_names.append(name)

    matched = total - len(unmatched_names)

    print(f"Matched {matched}/{total} activities to mineral processing stages.")
    #for dataset_name in unmatched_names:
    #    print(f"- {dataset_name}")


def extract_activity_db(db) -> 'tuple[List[Dict], str]':
    """
    Standardize database to wurst format.

    Args:
        db: The database object to load. Can be:
            - A brightway2 (bw2 or bw25) Database name string
            - A list of dictionaries in wurst format
    Returns:
        tuple[list, str]:
            - activities: The database in wurst format (list of dictionaries).
            - format_type: The recognized input format ("brightway" or "wurst").
    Raises:
        ValueError: If the input database format is not recognized as brightway or wurst.
    """

    print("Extracting database from brightway...")
    print("-------------------------------------")

    # Check if the input database is in brightway or wurst format
    format_type = _check_db_format(db)
    
    # If brightway, extract activities using wurst's extract_brightway2_databases function
    if format_type == "brightway":
        print(
            "Extracting database from brightway...\n"
            "-------------------------------------"
        )
        # To suppress print output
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
        print(
            "Scanning wurst format database...\n"
            "---------------------------------"
        )
        activities = db

    # Check if activity names contain stage aliases and print a summary
    _check_stage_naming_convention(activities)
    
    return activities, format_type
