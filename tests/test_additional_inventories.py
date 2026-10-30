"""Importing data/additional_inventories.xlsx: which sheets are imported and how they are linked."""

import copy

import bw2data as bd
import pytest

from conftest import BG_DB, BIOSPHERE_DB
from simpl_minerals.extract.extract_additional_lcis import extract_additional_lcis
from simpl_minerals.extract.extract_db import extract_activity_db

ADDITIONAL_DB = "additional_inventories"  # database name in the workbook's metadata sheet


def _names(activities):
    return {activity["name"] for activity in activities}


@pytest.fixture(scope="module")
def all_additional():
    """All additional inventories (superstructure mode imports every sheet)."""
    return extract_additional_lcis(bg_db=BG_DB, parameters_dict=None)


def test_nothing_is_imported_without_active_parameters(parameters):
    assert extract_additional_lcis(bg_db=BG_DB, parameters_dict=parameters["baseline"]) == []


@pytest.mark.parametrize(
    ("scenario", "expected"),
    [
        (
            "only_tailings bioleaching",
            {
                "treatment of sulfidic tailings, generic, bioleaching",
                "treatment of sulfidic tailings, generic, bioleaching (substitution)",
            },
        ),
        # Equipment electrification reuses the battery machines of the mine electrification sheet.
        (
            "only_electrification of equipment",
            {
                "usage, battery electric building machine",
                "usage, battery electric building machine, underground mining",
            },
        ),
        (
            "only_steam via heat pump",
            {
                "steam production, via high temperature heat pump",
                "heat from steam production, via high temperature heat pump",
                "high temperature heat pump production, for steam production",
            },
        ),
        ("only_energy efficiency M/C", set()),
    ],
)
def test_only_sheets_of_active_parameters_are_imported(parameters, scenario, expected):
    imported = extract_additional_lcis(bg_db=BG_DB, parameters_dict=parameters[scenario])
    assert _names(imported) == expected


def test_all_additional_exchanges_link_to_the_background(all_additional):
    """Every exchange must find its provider (bg_test / biosphere3 stand in for ecoinvent).

    On failure, add the listed entries to tests/data/background.yml if they exist in ecoinvent,
    or fix the name in additional_inventories.xlsx if they do not.
    """
    bio_keys = {flow.key for flow in bd.Database(BIOSPHERE_DB)}
    allowed = {BG_DB: {act.key for act in bd.Database(BG_DB)}, BIOSPHERE_DB: bio_keys}
    own_keys = {(activity["database"], activity["code"]) for activity in all_additional}

    missing = []
    for activity in all_additional:
        for exchange in activity["exchanges"]:
            if exchange["type"] == "production":
                continue
            key = tuple(exchange.get("input") or ())
            if key in own_keys or key in allowed.get(key[0] if key else None, set()):
                continue
            if exchange["type"] == "biosphere":
                categories = ", ".join(f'"{c}"' for c in exchange.get("categories", ()))
                missing.append(
                    f'  - {{name: "{exchange["name"]}", categories: [{categories}], '
                    f'unit: "{exchange["unit"]}"}}  # in "{activity["name"]}"'
                )
            else:
                missing.append(
                    f'  - {{name: "{exchange["name"]}", reference product: '
                    f'"{exchange.get("product")}", unit: "{exchange["unit"]}", '
                    f'location: "{exchange.get("location")}"}}  # in "{activity["name"]}"'
                )
    assert not missing, "Unlinked exchanges in additional_inventories.xlsx:\n" + "\n".join(missing)


def test_wurst_background_links_by_name_product_and_location():
    """With a wurst list as background (mode 2), exchanges are linked to datasets of that list."""
    background, _ = extract_activity_db(BG_DB)
    imported = extract_additional_lcis(bg_db=background, parameters_dict=None)
    background_keys = {(dataset["database"], dataset["code"]) for dataset in background}

    building_machine = next(
        exchange
        for activity in imported
        for exchange in activity["exchanges"]
        if exchange["name"] == "market for building machine"
    )
    assert tuple(building_machine["input"]) in background_keys


def test_activities_already_in_the_background_are_dropped(all_additional):
    """Re-running on a background that already holds an inventory must not duplicate it."""
    background, _ = extract_activity_db(BG_DB)
    biocarbon = next(a for a in all_additional if a["name"] == "pelletized biocarbon production")
    background.append(copy.deepcopy(biocarbon))

    imported = extract_additional_lcis(bg_db=background, parameters_dict=None)

    assert "pelletized biocarbon production" not in _names(imported)
    assert len(imported) == len(all_additional) - 1


def test_imported_exchanges_use_the_wurst_product_key(all_additional):
    exchanges = [exc for activity in all_additional for exc in activity["exchanges"]]
    assert not any("reference product" in exchange for exchange in exchanges)
    assert all(activity["database"] == ADDITIONAL_DB for activity in all_additional)


def test_heat_pump_steam_datasets_link_to_the_heat_pump(all_additional):
    """Both steam datasets use electricity and the heat pump, which is imported with them."""
    by_name = {activity["name"]: activity for activity in all_additional}
    heat_pump = by_name["high temperature heat pump production, for steam production"]
    for name in (
        "steam production, via high temperature heat pump",
        "heat from steam production, via high temperature heat pump",
    ):
        exchanges = {exc["name"]: exc for exc in by_name[name]["exchanges"]}
        assert tuple(exchanges[heat_pump["name"]]["input"]) == (
            heat_pump["database"],
            heat_pump["code"],
        )
        electricity = exchanges["market group for electricity, high voltage"]
        assert electricity["type"] == "technosphere"
        assert electricity["unit"] == "kilowatt hour"
