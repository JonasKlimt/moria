"""Importing data/additional_inventories.xlsx: which sheets are imported and how they are linked."""

import copy

import bw2data as bd
import pytest
from wurst import write_brightway2_database

from conftest import BG_DB, BIOSPHERE_DB, FG_DB, PARAMETER_FILE
from moria import parametrize_inventories
from moria.extract.extract_additional_lcis import extract_additional_lcis
from moria.extract.extract_db import extract_activity_db

ADDITIONAL_DB = "additional_inventories"  # database name in the workbook's metadata sheet
BIOLEACHING = "treatment of sulfidic tailings, generic, bioleaching"
SUBSTITUTION_FG_DB = "fg_substitution"

# (name, reference product, location) of each foreground credit -> kg per kg tailings:
# payable metal (t) x kg of the dataset per kg of that metal / tailings treated (t)
FG_CREDITS = {
    (
        "[M+C] Zinc (Zn) ore mining and concentration (for Smelting)",
        "Zn concentrate",
        "CN",
    ): -(1126 * 0.54375)
    / 167900,
    ("[M+C] Copper (Cu) ore mining and concentration (China)", "Cu concentrate", "CN"): -(
        335 * 6.4636
    )
    / 167900,
    ("[M+C] Nickel (Ni) ore mining and concentration (for NPI)", "Ni concentrate", "ID"): -(
        603 * 10
    )
    / 167900,
    ("[C+P] Cobalt hydroxide (Co(OH)2) production - Hydrometallurgy", "Co(OH)2", "CD"): -(
        1028 * 2.8569
    )
    / 167900,
    ("[M] Copper (Cu) ore mining (Cobalt production)", "Cu ore", "CD"): -(1028 * 290.911) / 167900,
}


def _fg_providers():
    """Stub foreground activities that supply the substituted co-products."""
    return [
        {
            "name": name,
            "reference product": product,
            "location": location,
            "unit": "kilogram",
            "database": SUBSTITUTION_FG_DB,
            "code": f"provider-{index}",
            "exchanges": [
                {
                    "name": name,
                    "product": product,
                    "location": location,
                    "unit": "kilogram",
                    "amount": 1.0,
                    "type": "production",
                }
            ],
        }
        for index, (name, product, location) in enumerate(FG_CREDITS)
    ]


def _bioleaching(parameters, **kwargs):
    """The imported bioleaching dataset, with its exchanges by name."""
    (activity,) = extract_additional_lcis(
        bg_db=BG_DB, parameters_dict=parameters["only_tailings bioleaching"], **kwargs
    )
    return {exchange["name"]: exchange for exchange in activity["exchanges"]}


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
            {"treatment of sulfidic tailings, generic, bioleaching"},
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


@pytest.mark.parametrize("multifunctionality", ["economic allocation", "substitution"])
def test_multifunctionality_keeps_one_untagged_bioleaching_dataset(parameters, multifunctionality):
    scenario = parameters["only_tailings bioleaching"]
    imported = extract_additional_lcis(
        bg_db=BG_DB, parameters_dict=scenario, multifunctionality=multifunctionality
    )
    assert _names(imported) == {"treatment of sulfidic tailings, generic, bioleaching"}


def test_multifunctionality_variants_differ_and_default_is_economic_allocation(parameters):
    scenario = parameters["only_tailings bioleaching"]

    def exchanges(**kwargs):
        imported = extract_additional_lcis(bg_db=BG_DB, parameters_dict=scenario, **kwargs)
        return sorted((e["name"], e["amount"]) for e in imported[0]["exchanges"])

    allocation = exchanges(multifunctionality="economic allocation")
    assert exchanges() == allocation
    assert exchanges(multifunctionality="substitution") != allocation


def test_unknown_multifunctionality_raises():
    with pytest.raises(ValueError, match="multifunctionality"):
        extract_additional_lcis(bg_db=BG_DB, multifunctionality="mass allocation")


def test_substitution_credits_foreground_datasets(parameters):
    providers = _fg_providers()
    exchanges = _bioleaching(
        parameters, multifunctionality="substitution", fg_activities=providers
    )

    for provider, (key, amount) in zip(providers, FG_CREDITS.items()):
        exchange = exchanges[key[0]]
        assert exchange["amount"] == pytest.approx(amount)
        assert exchange["input"] == (SUBSTITUTION_FG_DB, provider["code"])
    assert "zinc mine operation" not in exchanges


@pytest.mark.parametrize(
    "change",
    [None, {"location": "RoW"}, {"reference product": "other"}, {"unit": "ton"}],
    ids=["missing", "other location", "other product", "other unit"],
)
def test_substitution_falls_back_to_ecoinvent_as_a_whole(parameters, change):
    """One foreground dataset that is missing or only similar drops all of them."""
    providers = _fg_providers()
    if change is None:
        providers.pop()
    else:
        providers[-1].update(change)
    exchanges = _bioleaching(
        parameters, multifunctionality="substitution", fg_activities=providers
    )

    assert not {name for name, _, _ in FG_CREDITS} & set(exchanges)
    assert {"zinc mine operation", "cobalt production"} <= set(exchanges)


def test_economic_allocation_uses_revenue_shares(parameters):
    tailings_revenue = 167900 * 25
    co_product_revenue = 335 * 5610 + 1126 * 2040 + 1028 * 29750 + 603 * 13600 + 2 * 52279 * 12.75
    factor = tailings_revenue / (tailings_revenue + co_product_revenue)

    allocated = _bioleaching(parameters)
    unallocated = _bioleaching(parameters, multifunctionality="substitution")

    for name in ("market for sulfuric acid", "process-specific burdens, inert material landfill"):
        assert allocated[name]["amount"] == pytest.approx(unallocated[name]["amount"] * factor)
        assert allocated[name]["amount"] > 0


@pytest.fixture(scope="module")
def substitution_fg_db(bw_project):
    """Brightway foreground: the synthetic foreground plus the co-product suppliers."""
    activities, _ = extract_activity_db(FG_DB)
    write_brightway2_database(activities + _fg_providers(), SUBSTITUTION_FG_DB)
    return SUBSTITUTION_FG_DB


def _credit_databases(db_name):
    """Databases of the co-product suppliers used by the bioleaching activity."""
    bioleaching = next(a for a in bd.Database(db_name) if a["name"] == BIOLEACHING)
    suppliers = {exc.input["name"]: exc.input.key[0] for exc in bioleaching.technosphere()}
    return {suppliers[name] for name, _, _ in FG_CREDITS}


def test_credits_link_to_the_parametrized_foreground(substitution_fg_db):
    scenario = "only_tailings bioleaching"
    parametrize_inventories(
        substitution_fg_db,
        excel_filepath=PARAMETER_FILE,
        scenario_name=scenario,
        bg_db=BG_DB,
        multifunctionality="substitution",
    )

    exported = f"{substitution_fg_db}_{scenario}"
    assert _credit_databases(exported) == {exported}


def test_credits_link_within_the_superstructure_database(substitution_fg_db, tmp_path):
    result = parametrize_inventories(
        substitution_fg_db,
        excel_filepath=PARAMETER_FILE,
        bg_db=BG_DB,
        superstructure=True,
        path_to_scenario_difference_file=str(tmp_path / "scenario_difference.csv"),
        multifunctionality="substitution",
    )

    superstructure_db = result["superstructure_db"]
    assert _credit_databases(superstructure_db) == {superstructure_db}
