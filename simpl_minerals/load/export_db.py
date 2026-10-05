"""Write modified wurst activities back to Brightway, or hand them back as a wurst list.

Inputs are the parametrized activities from the transform stage. Output is a Brightway
database written to the active project, or the unchanged list for wurst input.
"""

import contextlib
import io
from typing import Any

import bw2data as bd
from wurst import write_brightway2_database


def _normalize_production_exchange_links(
    activities: list[dict[str, Any]], target_db_name: str
) -> None:
    """Ensure production exchanges are self-linked to their owning activity.

    Args:
        activities: Activities in wurst format, modified in place.
        target_db_name: Name of the database the activities are written to.
    """
    for activity in activities:
        activity_code = activity.get("code")
        if not activity_code:
            continue

        for exchange in activity.get("exchanges", []):
            if exchange.get("type") != "production":
                continue

            exchange["database"] = target_db_name
            exchange["input"] = (target_db_name, activity_code)
            exchange["output"] = (target_db_name, activity_code)


def export_activities(
    activities: list[dict[str, Any]],
    bg_db: str | list[dict[str, Any]],
    original_format: str,
    db_name: str | None = None,
) -> list[dict[str, Any]] | None:
    """Export the modified activity data back to its original format.

    Args:
        activities: The activity data in wurst format.
        bg_db: The background database. Not used by the export itself; kept so the call
            signature stays stable.
        original_format: The original format of the input database, "brightway" or "wurst".
        db_name: Name of the brightway database to export to. Required when
            original_format is "brightway".

    Returns:
        The activities list if original_format is "wurst"; None if the data was written to
        brightway.

    Raises:
        ValueError: If original_format is "brightway" but db_name is not provided.
    """
    if original_format == "wurst":
        print(
            "\n"
            "Returned modified activities in wurst format.\n"
            "---------------------------------------------"
        )
        return activities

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
    # Overwrite an existing database of the same name
    if db_name in bd.databases:
        print(f"Database '{db_name}' already exists. Overwriting...")
        del bd.databases[db_name]
    else:
        print(f"Creating new database '{db_name}'...")

    _normalize_production_exchange_links(activities, db_name)
    # Suppress print output from wurst
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        write_brightway2_database(activities, db_name)

    print(f"Created database '{db_name}'")
    return None
