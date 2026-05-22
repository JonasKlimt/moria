"""Export modified activity data back to its original format."""

import contextlib
import io

from typing import Dict, List

import bw2data as bd
import wurst as ws
from wurst import write_brightway2_database


def export(activities: List[Dict], bg_db: str, original_format: str, db_name: str = None) -> 'List[Dict] | None':
    """
    Export the modified activity data back to its original format.

    Args:
        activities (list): The activity data in wurst format (list of dictionaries).
        bg_db (str): The brightway background database name.
        original_format (str): The original format of the input database.
            Must be either "brightway" or "wurst".
        db_name (str, optional): The name of the brightway database to export to.
            Required if original_format is "brightway". Defaults to None.

    Returns:
        list or None: If original_format is "wurst", returns the activities list.
                      If original_format is "brightway", returns None (data is written to brightway directly).

    Raises:
        ValueError: If original_format is "brightway" but db_name is not provided.
    """

    # Used to suppress print output
    redirect = contextlib.redirect_stdout(io.StringIO())
    redirect_stderr = contextlib.redirect_stderr(io.StringIO())

    if original_format == "brightway":
        print(
            "\n"
            "Exporting modified activities back to brightway...\n"
            "--------------------------------------------------"
        )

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
            print(f"Creating new database '{db_name}'...")

        # Write the modified activities back to the brightway database
        with redirect, redirect_stderr: # suppress print output from wurst
            write_brightway2_database(activities, db_name)


        print(f"Created database '{db_name}'")
        
        return None

    elif original_format == "wurst":
        print(
            "\n"
            "Returned modified activities in wurst format.\n"
            "---------------------------------------------"
        )
        return activities
