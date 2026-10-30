"""Several locations or activity substrings in one parameter cell, separated by ";"."""

import pandas as pd
import pytest

from simpl_minerals.extract.extract_parameters import extract_parameter_excel
from test_activity_location_scope import (  # noqa: F401  (scope_activities is a fixture)
    CU_CL,
    CU_CN,
    CU_US,
    NI_CN,
    NI_ID,
    NI_NC,
    PARAMETER,
    _applied_values,
    scope_activities,
)

CASES = {
    "two locations": ([(None, "CN; CL", 0.4)], {CU_CN: 0.4, NI_CN: 0.4, CU_CL: 0.4}),
    "no space after separator": ([(None, "CN;CL", 0.4)], {CU_CN: 0.4, NI_CN: 0.4, CU_CL: 0.4}),
    "two activities": (
        [("copper; nickel", None, 0.3)],
        {CU_CL: 0.3, CU_CN: 0.3, CU_US: 0.3, NI_ID: 0.3, NI_NC: 0.3, NI_CN: 0.3},
    ),
    "activity and two locations": (
        [("nickel", "ID; NC", 0.5)],
        {NI_ID: 0.5, NI_NC: 0.5},
    ),
    "multi-location row is less specific than activity and location": (
        [("copper", "CN", 0.5), (None, "CN; CL", 0.2)],
        {CU_CN: 0.5, NI_CN: 0.2, CU_CL: 0.2},
    ),
}


@pytest.mark.parametrize("rows, expected", CASES.values(), ids=CASES.keys())
def test_several_terms_in_one_cell(scope_activities, tmp_path, rows, expected):
    cut, _, _ = _applied_values(scope_activities, tmp_path, rows)

    for key, value in cut.items():
        assert value == pytest.approx(expected.get(key, 0.0)), key


def _read(tmp_path, rows):
    path = tmp_path / "parameters.xlsx"
    pd.DataFrame(
        {
            "parameters": [PARAMETER] * len(rows),
            "activity": [activity for activity, _, _ in rows],
            "location": [location for _, location, _ in rows],
            "scn": [value for _, _, value in rows],
        }
    ).to_excel(path, sheet_name="parameters", index=False)
    return extract_parameter_excel(path)


@pytest.mark.parametrize(
    "rows, message",
    [
        ([(None, "CN;;CL", 0.4)], "empty entry"),
        ([(None, "CN; ", 0.4)], "empty entry"),
        ([("copper;", None, 0.4)], "empty entry"),
        ([(None, "CN; CN", 0.4)], "lists an entry twice"),
        ([("copper; COPPER", None, 0.4)], "lists an entry twice"),
        ([(None, "global; CN", 0.4)], 'combines "global"'),
        ([(None, "CN; CL", 0.4), (None, "CL", 0.2)], "listed more than once"),
        ([("copper; nickel", None, 0.4), ("nickel", None, 0.2)], "listed more than once"),
    ],
)
def test_invalid_cells_raise(tmp_path, rows, message):
    with pytest.raises(ValueError, match=message):
        _read(tmp_path, rows)


def test_disjoint_multi_term_rows_are_accepted(tmp_path):
    entries = _read(tmp_path, [(None, "CN; CL", 0.4), (None, "ID; NC", 0.2)])["scn"][PARAMETER]

    assert [entry["location"] for entry in entries] == ["CN; CL", "ID; NC"]


def test_every_unmatched_entry_is_warned_about(scope_activities, tmp_path, capsys):
    """Entries without a targeted activity are named, matching entries are not."""
    rows = [("copper; coper", "CN; CO: CL", 0.4)]
    _applied_values(scope_activities, tmp_path, rows)
    out = capsys.readouterr().out

    assert 'whose name contains "coper"' in out
    assert 'in location "CO: CL"' in out
    assert 'whose name contains "copper"' not in out
    assert 'in location "CN"' not in out
