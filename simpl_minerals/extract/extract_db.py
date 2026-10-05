"""Load an LCI database, check its activity names against the naming convention, and return wurst.

Input is a Brightway database name or a wurst list; the naming aliases come from
config/mineral_dataset_naming_convention.yml. Output is the activities in wurst format.
"""

import contextlib
import io
from pathlib import Path
from typing import Any

import bw2data as bd
from wurst import extract_brightway2_databases

from ..utils.load_utils import load_yaml

CONFIG_DIR = Path(__file__).parent.parent / "config"
STAGE_ALIASES_FILE = CONFIG_DIR / "mineral_dataset_naming_convention.yml"


def _check_db_format(db: str | list[dict[str, Any]]) -> str:
    """Return the recognized input database format.

    Supported formats are "brightway" (database name present in the active Brightway
    project) and "wurst" (non-empty list of activity dictionaries whose first five
    activities have an ``exchanges`` list of exchange dictionaries).

    Args:
        db: Database object to validate.

    Returns:
        Either "brightway" or "wurst".

    Raises:
        ValueError: If the input does not match a supported format.
    """
    if isinstance(db, str):
        if db in bd.databases:
            return "brightway"
        raise ValueError(f"No database named '{db}' found in the brightway project")

    if isinstance(db, list) and db and all(isinstance(act, dict) for act in db):
        has_valid_exchanges = all(
            isinstance(act.get("exchanges"), list)
            and all(isinstance(exch, dict) for exch in act["exchanges"])
            for act in db[:5]
        )
        if has_valid_exchanges:
            return "wurst"

    raise ValueError("Input database format not recognized as brightway or wurst.")


def _flatten_aliases(aliases: dict[str, list[str]]) -> list[str]:
    """Return all aliases of a configured alias group as one lowercase list."""
    return [str(alias).lower() for alias_list in aliases.values() for alias in alias_list]


def _check_stage_naming_convention(activities: list[dict[str, Any]]) -> None:
    """Print how many activities match a stage alias and a material alias.

    Aliases come from the YAML naming convention file and are matched case-insensitively
    against the activity name.

    Args:
        activities: The database in wurst format.
    """
    config = load_yaml(STAGE_ALIASES_FILE)
    stage_aliases = _flatten_aliases(config.get("stage_aliases", {}))
    material_aliases = _flatten_aliases(config.get("material_aliases", {}))

    matched = 0
    for activity in activities:
        # Leading space so word-start material aliases (e.g. " al ") match at the name start.
        name = f' {str(activity.get("name", "")).lower()}'
        if any(alias in name for alias in stage_aliases) and any(
            alias in name for alias in material_aliases
        ):
            matched += 1

    print(
        f"Matched {matched}/{len(activities)} activities to mineral processing stages and materials."
    )


def extract_activity_db(db: str | list[dict[str, Any]]) -> tuple[list[dict[str, Any]], str]:
    """Standardize a database to wurst format.

    Args:
        db: A Brightway (bw2 or bw25) database name, or a list of dictionaries in wurst
            format.

    Returns:
        The database in wurst format and the recognized input format ("brightway" or
        "wurst").

    Raises:
        ValueError: If the input database format is not recognized as brightway or wurst.
    """
    print("Extracting database from brightway...")
    print("-------------------------------------")

    format_type = _check_db_format(db)

    if format_type == "brightway":
        print("Extracting database from brightway...\n" "-------------------------------------")
        # Suppress print output from wurst
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            activities = extract_brightway2_databases([db])
    else:
        print("Scanning wurst format database...\n" "---------------------------------")
        activities = db

    _check_stage_naming_convention(activities)

    return activities, format_type
