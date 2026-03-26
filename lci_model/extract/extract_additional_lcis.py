"""Extract additional LCI activities from Excel file and convert to wurst format."""

import contextlib
import io
from pathlib import Path
from typing import Dict, List

import bw2io as bi


# Additional inventories live in lci_model/data
ADDITIONAL_LCI_PATH = Path(__file__).parent.parent / "data" / "additional_inventories.xlsx"


def extract_additional_lcis(excel_path: Path = ADDITIONAL_LCI_PATH) -> List[Dict]:
    """
    Extract additional LCI activities from Excel file and convert to wurst format.

    Args:
        excel_path (Path): Path to the Excel file containing additional LCI activities.
            Defaults to 'data/additional_inventories.xlsx' relative to this script.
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

    # Retrieve the processed data in dictionary format
    additional_activities = importer.data

    return additional_activities
