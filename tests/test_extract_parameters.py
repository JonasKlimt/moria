"""Reading the Excel parameter file: structure, value relative to the default, validation."""

import math

import pandas as pd
import pytest

from simpl_minerals.extract.extract_parameters import extract_parameter_excel
from simpl_minerals.utils.parameter_value_utils import resolve_parameter_value


def _write_parameters(tmp_path, rows, scenarios=("scenario",)):
    """Write a minimal parameter workbook; rows are (parameter, location, default, *values)."""
    columns = ["parameters", "location", "default", *scenarios]
    path = tmp_path / "parameters.xlsx"
    pd.DataFrame(rows, columns=columns).to_excel(path, sheet_name="parameters", index=False)
    return path


# --- structure of the test parameter file ---


def test_every_scenario_column_becomes_a_scenario(parameters):
    assert {"baseline", "all", "below_default", "location_rows"} <= set(parameters)
    assert not {"default", "location", "description"} & set(parameters)


def test_entry_carries_value_default_and_location(parameters):
    entry = parameters["only_energy efficiency P/R"]["energy efficiency P/R"]
    assert entry["value"] == 0.7
    assert entry["default"] == 0.2
    assert math.isnan(entry["location"])
    assert entry["relative_to_default"] is True


def test_parameter_listed_in_several_rows_becomes_a_list(parameters):
    entries = parameters["location_rows"]["mine electrification"]
    assert [entry["value"] for entry in entries][1:] == [0.5, 0.2]
    assert [entry["location"] for entry in entries][1:] == ["ID", "NC"]


# --- value relative to the default ---


@pytest.mark.parametrize(
    ("name", "value", "default", "relative", "expected"),
    [
        ("energy efficiency P/R", 0.5, 0.2, True, 0.3),  # applied: scenario - default
        ("energy efficiency P/R", 0.5, None, True, 0.5),  # blank default counts as 0
        ("energy efficiency P/R", 0.2, 0.2, True, None),  # equal to default: inactive
        ("energy efficiency P/R", 0.1, 0.2, True, None),  # below default: inactive
        ("energy efficiency P/R", None, 0.2, True, None),  # blank: inactive
        ("energy efficiency P/R", 0, None, True, None),  # zero: inactive
        ("energy efficiency P/R", 0.5, 0.2, False, 0.5),  # IAM input is absolute
        ("ore grade copper", 0.01, 0.02, True, 0.01),  # ore grade keeps the absolute value
    ],
)
def test_resolve_parameter_value(name, value, default, relative, expected):
    result = resolve_parameter_value(name, value, default, relative, warn=False)
    assert result == pytest.approx(expected) if expected is not None else result is None


def test_value_below_default_prints_warning(capsys):
    resolve_parameter_value("energy efficiency P/R", 0.1, 0.2, True)
    assert "below its default" in capsys.readouterr().out


# --- validation ---


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        ([("mine electrification", None, None, "high")], "blank or numeric"),
        ([("mine electrification", None, None, 1.5)], r"outside the allowed range \[0, 1\]"),
        ([("mine electrification", None, 2.0, 0.5)], "Default values outside"),
        (
            [("tailings bioleaching", None, None, 0.6), ("tailings backfilling", None, None, 0.5)],
            "share group 'sulfidic tailings' is greater than 1",
        ),
        (
            [("water circularity", None, None, 0.6), ("water source", None, None, 0.5)],
            "share group 'water supply' is greater than 1",
        ),
        ([("ore grade copper", None, None, 0.01)], "need a default ore grade"),
        (
            [
                ("mine electrification", None, None, 0.5),
                ("mine electrification", "global", None, 0.2),
            ],
            "more than once for the same location",
        ),
    ],
    ids=[
        "text value",
        "value above 1",
        "default above 1",
        "tailings share above 1",
        "water share above 1",
        "ore grade without default",
        "duplicate location",
    ],
)
def test_invalid_input_raises(tmp_path, rows, message):
    with pytest.raises(ValueError, match=message):
        extract_parameter_excel(_write_parameters(tmp_path, rows))


def test_share_group_is_checked_per_location(tmp_path):
    rows = [("tailings bioleaching", "ID", None, 0.6), ("tailings backfilling", "NC", None, 0.5)]
    scenarios = extract_parameter_excel(_write_parameters(tmp_path, rows))
    assert len(scenarios["scenario"]) == 2


def test_unknown_parameter_name_prints_warning(tmp_path, capsys):
    rows = [("energy efficiency", None, None, 0.5)]  # old name, now "... M/C" and "... P/R"
    extract_parameter_excel(_write_parameters(tmp_path, rows))
    assert "not defined in parameter_mapping.yml" in capsys.readouterr().out
