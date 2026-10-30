"""A parameter row can be scoped to a location, to an activity-name substring, or to both.

Specification (tested with mine electrification, which only touches mining/concentration):

- location only: just the activities in exactly that location
- activity only: just the activities whose name contains the text (case-insensitive)
- both: just the activities matching both
- several rows (e.g. copper + CN, copper, general): the most specific row wins, so copper CN gets
  the copper-CN value, other copper activities the copper value, every other activity the general
  value. The order of the rows does not matter.

The activity text goes into an `activity` column of the parameter Excel next to `location`.
"""

import copy

import pandas as pd
import pytest

from conftest import BG_DB, changed_amounts, exchange_amounts
from expected_changes import CU_MINE, DIESEL, MINE_ID, NI_MINING
from simpl_minerals.extract.extract_additional_lcis import extract_additional_lcis
from simpl_minerals.extract.extract_parameters import extract_parameter_excel
from simpl_minerals.transform.parametrization import apply_parameters

PARAMETER = "mine electrification"
CU_PROCESS = "Copper (Cu) cathode production"  # not mining/concentration: must never change

CU_CL, CU_CN, CU_US = (CU_MINE, "CL"), (CU_MINE, "CN"), (CU_MINE, "US")
NI_ID, NI_NC, NI_CN = (NI_MINING, "ID"), (NI_MINING, "NC"), (NI_MINING, "CN")
CU_PROCESS_CN = (CU_PROCESS, "CN")
MINING = [CU_CL, CU_CN, CU_US, NI_ID, NI_NC, NI_CN]
DECOYS = [CU_PROCESS_CN]


def _find(activities, name, location):
    return next(a for a in activities if a["name"] == name and a["location"] == location)


def _twin(activity, name, location):
    twin = copy.deepcopy(activity)
    twin["name"], twin["location"] = name, location
    return twin


@pytest.fixture
def scope_activities(fg_activities):
    """Mining activities of copper and nickel in several locations, plus a copper non-mining decoy.

    All carry a diesel exchange, which mine electrification reduces by the applied value.
    """
    copper = _find(fg_activities, *CU_CL)
    nickel = _find(fg_activities, *NI_ID)
    return [
        copy.deepcopy(copper),
        _twin(copper, *CU_CN),
        _twin(copper, *CU_US),
        copy.deepcopy(nickel),
        copy.deepcopy(_find(fg_activities, *NI_NC)),
        _twin(nickel, *NI_CN),
        _twin(copper, *CU_PROCESS_CN),
    ]


def _write_parameter_file(path, rows):
    """Write a parameter workbook: one mine electrification row per (activity, location, value)."""
    pd.DataFrame(
        {
            "parameters": [PARAMETER] * len(rows),
            "activity": [activity for activity, _, _ in rows],
            "location": [location for _, location, _ in rows],
            "default": [None] * len(rows),
            "scn": [value for _, _, value in rows],
        }
    ).to_excel(path, sheet_name="parameters", index=False)


def _applied_values(scope_activities, tmp_path, rows):
    """Run the scenario; return the diesel cut per (name, location) and the activities before/after."""
    path = tmp_path / "parameters.xlsx"
    _write_parameter_file(path, rows)
    parameters = extract_parameter_excel(path)["scn"]

    before = scope_activities + extract_additional_lcis(bg_db=BG_DB, parameters_dict=parameters)
    after = apply_parameters(copy.deepcopy(before), parameters, BG_DB)
    before_diesel = {
        key[:2]: amount
        for key, amount in exchange_amounts(before).items()
        if key[2] == DIESEL
    }
    after_diesel = {
        key[:2]: amount
        for key, amount in exchange_amounts(after).items()
        if key[2] == DIESEL
    }
    cut = {key: 1 - after_diesel[key] / before_diesel[key] for key in before_diesel}
    return cut, before, after


COPPER_CN_ROW = ("copper", "CN", 0.5)
COPPER_ROW = ("copper", None, 0.3)
GENERAL_ROW = (None, None, 0.1)

CASES = {
    "location only": ([(None, "CN", 0.4)], {CU_CN: 0.4, NI_CN: 0.4}),
    "activity only": ([COPPER_ROW], {CU_CL: 0.3, CU_CN: 0.3, CU_US: 0.3}),
    "activity only, any case": ([("COPPER", None, 0.3)], {CU_CL: 0.3, CU_CN: 0.3, CU_US: 0.3}),
    "activity and location": ([COPPER_CN_ROW], {CU_CN: 0.5}),
    "copper CN, copper and general": (
        [COPPER_CN_ROW, COPPER_ROW, GENERAL_ROW],
        {CU_CN: 0.5, CU_CL: 0.3, CU_US: 0.3, NI_ID: 0.1, NI_NC: 0.1, NI_CN: 0.1},
    ),
    "general, copper and copper CN (reversed order)": (
        [GENERAL_ROW, COPPER_ROW, COPPER_CN_ROW],
        {CU_CN: 0.5, CU_CL: 0.3, CU_US: 0.3, NI_ID: 0.1, NI_NC: 0.1, NI_CN: 0.1},
    ),
}


@pytest.mark.parametrize("rows, expected", CASES.values(), ids=CASES.keys())
def test_parameter_scope(scope_activities, tmp_path, rows, expected):
    """Every mining activity is cut by exactly the value of the most specific matching row."""
    cut, before, after = _applied_values(scope_activities, tmp_path, rows)

    for key in MINING:
        assert cut[key] == pytest.approx(expected.get(key, 0.0)), key
    # Mining only: the copper process in CN keeps all its exchanges, whatever the rows say.
    assert not any(key[:2] in DECOYS for key in changed_amounts(before, after))


def test_scoped_run_leaves_unmatched_activities_untouched(scope_activities, tmp_path):
    """Nothing but the matched activities changes at all (not only their diesel exchange)."""
    _, before, after = _applied_values(scope_activities, tmp_path, [COPPER_CN_ROW])
    changed = changed_amounts(before, after)

    assert {key[:2] for key in changed} == {CU_CN}
    assert MINE_ID[DIESEL] > 0  # the nickel mines do have diesel to cut, so "untouched" is real
