"""Extract additional LCI activities from Excel file and convert to wurst format."""

import contextlib
import io
from pathlib import Path
from typing import Dict, List

import bw2io as bi


# Additional inventories live in lci_model/data
ADDITIONAL_LCI_PATH = Path(__file__).parent.parent / "data" / "additional_inventories.xlsx"


def _match_to_wurst_format(additional_activities) -> None:
    """
    Convert the additional activities to wurst format.

    Args:
        additional_activities: The raw additional activities extracted from the Excel file.
    Returns:
        nothing: The additional activities are modified in place to match wurst format.
    """
    # Change "reference product" to "product" for consistency with wurst format
    for activity in additional_activities:
        for exchange in activity.get("exchanges", []):
            if "reference product" in exchange:
                exchange["product"] = exchange["reference product"]
                del exchange["reference product"]
    return


def extract_additional_lcis(excel_path: Path = ADDITIONAL_LCI_PATH, bg_db: str = None) -> List[Dict]:
    """
    Extract additional LCI activities from Excel file and convert to wurst format.

    Args:
        excel_path (Path): Path to the Excel file containing additional LCI activities.
            Defaults to 'data/additional_inventories.xlsx' relative to this script.
        bg_db (str): The brightway background database name to match the additional activities to.
    Returns:
        List[Dict]: List of additional LCI activities in wurst format.
    """
    redirect = contextlib.redirect_stdout(io.StringIO())
    redirect_stderr = contextlib.redirect_stderr(io.StringIO())

    with redirect, redirect_stderr:
        # Load additional inventories from Excel file using brightways bw2io importer
        importer = bi.ExcelImporter(excel_path)

        # Apply default strategies to process the data and assign codes to activities
        importer.apply_strategies()

        # Match the additional inventories with the background database
        importer.match_database(bg_db)

    # Retrieve the processed data in dictionary format
    additional_activities = importer.data

    # Convert to wurst format
    _match_to_wurst_format(additional_activities)

    return additional_activities
