"""The public entry point parametrize_inventories in every invocation mode."""

import copy

import bw2data as bd
import pandas as pd
import pytest

from conftest import BG_DB, FG_DB, PARAMETER_FILE, changed_amounts, exchange_amounts
from expected_changes import EXPECTED_CHANGES
from simpl_minerals import parametrize_inventories
from simpl_minerals.extract.extract_db import extract_activity_db
from simpl_minerals.main import _resolve_mode

SCENARIOS = ["only_mine electrification", "all"]


@pytest.fixture(scope="module")
def two_scenario_file(tmp_path_factory):
    """Parameter file with two scenarios of tests/data/test_parameters.xlsx."""
    sheet = pd.read_excel(PARAMETER_FILE, sheet_name="parameters")
    path = tmp_path_factory.mktemp("parameters") / "two_scenarios.xlsx"
    sheet[["parameters", "location", "description", "default", *SCENARIOS]].to_excel(
        path, sheet_name="parameters", index=False
    )
    return path


def _amounts_of(db_name):
    activities, _ = extract_activity_db(db_name)
    return _case_insensitive(exchange_amounts(activities))


def _case_insensitive(amounts):
    """Lowercase exchange names: Brightway stores biosphere flows under the flow's own spelling,
    while some additional inventories spell them in lowercase."""
    return {(*key[:2], key[2].lower()): amount for key, amount in amounts.items()}


def _activity_ids(activities):
    return {(activity["name"], activity["location"]) for activity in activities}


# --- mode resolution ---


@pytest.mark.parametrize(
    ("fg_db", "excel", "iam", "bg_db", "superstructure", "mode"),
    [
        ("fg", "file.xlsx", None, "bg", False, "mode_1_brightway_excel"),
        ([{}], "file.xlsx", None, None, False, "mode_2_wurst_excel"),
        ([{}], None, object(), None, False, "mode_3_wurst_iam"),
        ("fg", "file.xlsx", None, "bg", True, "mode_4_brightway_superstructure"),
    ],
)
def test_mode_is_resolved_from_the_arguments(fg_db, excel, iam, bg_db, superstructure, mode):
    assert _resolve_mode(fg_db, excel, iam, bg_db, superstructure) == mode


# --- mode 1: Brightway foreground + Excel ---


@pytest.fixture(scope="module")
def mode_1_result(bw_project, two_scenario_file):
    return parametrize_inventories(FG_DB, excel_filepath=two_scenario_file, bg_db=BG_DB)


def test_mode_1_writes_one_database_per_scenario(mode_1_result):
    assert set(mode_1_result) == set(SCENARIOS)
    for scenario, activities in mode_1_result.items():
        written = _amounts_of(f"{FG_DB}_{scenario}")
        assert _case_insensitive(exchange_amounts(activities)) == pytest.approx(written)


def test_mode_1_matches_the_isolated_parameter(mode_1_result, run_scenario):
    _, after = run_scenario("only_mine electrification")
    written = _amounts_of(f"{FG_DB}_only_mine electrification")
    assert written == pytest.approx(_case_insensitive(exchange_amounts(after)))


def test_mode_1_leaves_the_foreground_untouched(mode_1_result, fg_activities):
    assert _amounts_of(FG_DB) == pytest.approx(_case_insensitive(exchange_amounts(fg_activities)))


def test_unknown_scenario_raises(two_scenario_file):
    with pytest.raises(ValueError, match="not found in parameter file"):
        parametrize_inventories(
            FG_DB, excel_filepath=two_scenario_file, bg_db=BG_DB, scenario_name="missing"
        )


# --- mode 2: wurst list + Excel (the list is foreground and background) ---


@pytest.fixture
def wurst_database(fg_activities):
    background, _ = extract_activity_db(BG_DB)
    return fg_activities + background


def test_mode_2_changes_the_expected_flows_and_not_the_input(wurst_database, two_scenario_file):
    original = copy.deepcopy(wurst_database)
    result = parametrize_inventories(
        wurst_database,
        excel_filepath=two_scenario_file,
        scenario_name="only_mine electrification",
    )

    assert exchange_amounts(wurst_database) == exchange_amounts(original)
    input_ids = _activity_ids(original)
    changed = changed_amounts(
        original,
        [activity for activity in result if (activity["name"], activity["location"]) in input_ids],
    )
    assert changed == pytest.approx(EXPECTED_CHANGES["mine electrification"])


def test_mode_2_needs_a_single_scenario(wurst_database, two_scenario_file):
    with pytest.raises(ValueError, match="requires a single scenario"):
        parametrize_inventories(wurst_database, excel_filepath=two_scenario_file)


# --- mode 4: superstructure database + scenario difference file ---


@pytest.fixture(scope="module")
def mode_4_result(mode_1_result, two_scenario_file, tmp_path_factory):
    path = tmp_path_factory.mktemp("sdf") / "scenario_difference.csv"
    return parametrize_inventories(
        FG_DB,
        excel_filepath=two_scenario_file,
        bg_db=BG_DB,
        superstructure=True,
        path_to_scenario_difference_file=str(path),
    )


def test_mode_4_writes_base_database_and_difference_file(mode_4_result):
    assert mode_4_result["superstructure_db"] in bd.databases
    assert mode_4_result["scenario_difference_file"].exists()
    assert set(SCENARIOS) <= set(mode_4_result["sdf"].columns)


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_superstructure_reproduces_mode_1(mode_1_result, mode_4_result, scenario):
    """Base database with the scenario column of the SDF applied == mode 1 database."""
    amounts = _amounts_of(mode_4_result["superstructure_db"])
    for _, row in mode_4_result["sdf"].iterrows():
        key = (row["to activity name"], row["to location"], row["from activity name"].lower())
        amounts[key] = row[scenario]

    mode_1_activities, _ = extract_activity_db(f"{FG_DB}_{scenario}")
    mode_1 = _case_insensitive(exchange_amounts(mode_1_activities))
    mode_1_ids = _activity_ids(mode_1_activities)
    # The superstructure holds every additional inventory; only compare what mode 1 wrote.
    # Exchanges that exist in another scenario only have amount 0 in this scenario's column.
    superstructure = {key: amount for key, amount in amounts.items() if key[:2] in mode_1_ids}
    for key in superstructure.keys() | mode_1.keys():
        assert superstructure.get(key, 0.0) == pytest.approx(mode_1.get(key, 0.0)), key
