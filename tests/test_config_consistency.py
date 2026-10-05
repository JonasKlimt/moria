"""The configuration files, handlers, inventories and tests must describe the same parameters.

These tests fail first when a parameter is added, renamed or removed in only one place.
"""

import openpyxl

from expected_changes import EXPECTED_CHANGES
from simpl_minerals.extract.extract_additional_lcis import (
    ADDITIONAL_LCI_PATH,
    DEPENDENT_SHEETS_BY_PARAMETER,
)
from simpl_minerals.transform.handlers import PARAMETER_HANDLERS
from simpl_minerals.transform.parametrization import MAPPING_FILE
from simpl_minerals.utils.load_utils import load_yaml

MAPPED_PARAMETERS = set(load_yaml(MAPPING_FILE)["parameters"])


def _imported_sheet_names() -> list[str]:
    """Worksheets bw2io imports activities from: A1 is "Activity" (not "skip" or metadata)."""
    workbook = openpyxl.load_workbook(ADDITIONAL_LCI_PATH, read_only=True)
    return [
        sheet.title
        for sheet in workbook.worksheets
        if next(sheet.iter_rows(max_row=1, max_col=1, values_only=True))[0] == "Activity"
    ]


def test_every_mapped_parameter_has_a_handler():
    assert MAPPED_PARAMETERS - set(PARAMETER_HANDLERS) == set()


def test_every_handler_is_mapped():
    assert set(PARAMETER_HANDLERS) - MAPPED_PARAMETERS == set()


def test_imported_inventory_sheets_are_named_after_a_parameter():
    # A sheet named differently is imported for every scenario instead of only when needed.
    shared_sheets = set().union(*DEPENDENT_SHEETS_BY_PARAMETER.values())
    unknown = set(_imported_sheet_names()) - MAPPED_PARAMETERS - shared_sheets
    assert unknown == set(), f"Rename these sheets or mark them 'skip' in A1: {unknown}"


def test_every_parameter_has_a_test_scenario(parameters):
    missing = {name for name in MAPPED_PARAMETERS if f"only_{name}" not in parameters}
    assert missing == set(), "Add an only_<parameter> column to tests/data/test_parameters.xlsx"


def test_every_parameter_has_expected_changes():
    assert set(EXPECTED_CHANGES) == MAPPED_PARAMETERS
