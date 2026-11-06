"""Coal/coke heat goes to biobased reductant, not to high T heat via H2.

A small in-memory database (wurst foreground and background list) with realistic ecoinvent-style
names. The focus is on decoys: exchanges that contain "coal" or "heat" but must be left alone by
one or both parameters.
"""

import copy
from typing import Any

import pytest

from moria.transform.parametrization import (
    apply_parameters,
    collect_created_activities,
)
from conftest import BG_DB
from moria.utils.db_modification_utils import clear_lookup_caches, find_supplier_dataset

D = 0.5
H2 = "high T heat generation via H2"
BIOBASED = "biobased reductant"

# Background providers (name, reference product, location, unit)
COAL_HEAT = "heat production, at hard coal industrial furnace 1-10MW"
COKE_HEAT = "heat production, hard coal coke, at industrial furnace 1-10MW"
COGEN_HEAT = "heat and power co-generation, hard coal"
NO_REDUCTANT_HEAT = "heat production, at hard coal industrial furnace 100kW"
COAL_GAS = "market for coal gas"
HARD_COAL = "market for hard coal"
COKE = "market for coke"
COAL_ELECTRICITY = "electricity production, hard coal"
NG_HEAT = "market for heat, district or industrial, natural gas"
H2_HEAT = "heat production, from hydrogen-fired one gigawatt gas turbine"
BIOCARBON = "pelletized biocarbon production"
CHIMNEY = "chimney, 1MW industrial furnace"
HYDROGEN = "hydrogen, gaseous, low pressure"
HEAT_PRODUCT = "heat, district or industrial, other than natural gas"
CO2 = "Carbon dioxide, fossil"

# Names of the biobased copies
BIO_COAL_HEAT = "heat production, at bio-based coke industrial furnace 1-10MW"
BIO_COKE_HEAT = "heat production, bio-based coke, at industrial furnace 1-10MW"

CONSUMER = "Nickel (Ni) purification, coal heat"  # generic activity: no reductant use of coal
CONSUMER_2 = "Ferronickel (FeNi) smelting, RKEF reuse"  # ferro/RKEF: coal is a reductant
FERRO = "Ferronickel (FeNi) smelting, RKEF"
CONCENTRATION = "[C] Ni ore concentration, coal heat"  # stage not covered by biobased reductant


def _provider(name: str, product: str, unit: str, location: str, inputs=()) -> dict[str, Any]:
    """Background dataset with one production exchange and the given technosphere inputs."""
    code = f"{name}|{location}"
    production = {"type": "production", "name": name, "amount": 1.0, "unit": unit}
    return {
        "name": name,
        "reference product": product,
        "location": location,
        "unit": unit,
        "database": "bg",
        "code": code,
        "exchanges": [production, *inputs],
    }


def _input(name: str, product: str, unit: str, amount: float, location: str) -> dict[str, Any]:
    return {
        "type": "technosphere",
        "name": name,
        "product": product,
        "unit": unit,
        "amount": amount,
        "location": location,
        "input": ("bg", f"{name}|{location}"),
        "database": "bg",
    }


def _co2(amount: float) -> dict[str, Any]:
    return {
        "type": "biosphere",
        "name": CO2,
        "categories": ("air",),
        "unit": "kilogram",
        "amount": amount,
    }


def _background() -> list[dict[str, Any]]:
    chimney = _input(CHIMNEY, "chimney", "unit", 1e-9, "GLO")
    return [
        _provider(
            COAL_HEAT,
            HEAT_PRODUCT,
            "megajoule",
            "RoW",
            [_input(HARD_COAL, "hard coal", "kilogram", 0.045, "RoW"), chimney, _co2(0.095)],
        ),
        _provider(
            COKE_HEAT,
            HEAT_PRODUCT,
            "megajoule",
            "RoW",
            [_input(COKE, "coke", "megajoule", 1.2, "GLO"), chimney, _co2(0.11)],
        ),
        _provider(COGEN_HEAT, HEAT_PRODUCT, "megajoule", "RoW", [_co2(0.1)]),
        _provider(NO_REDUCTANT_HEAT, HEAT_PRODUCT, "megajoule", "RoW", [chimney, _co2(0.1)]),
        _provider(COAL_GAS, "coal gas", "megajoule", "RoW"),
        _provider(HARD_COAL, "hard coal", "kilogram", "RoW"),
        _provider(COKE, "coke", "megajoule", "GLO"),
        _provider(COAL_ELECTRICITY, "electricity, high voltage", "kilowatt hour", "ID"),
        _provider(NG_HEAT, "heat, district or industrial, natural gas", "megajoule", "RoW"),
        _provider(H2_HEAT, "heat, district or industrial, hydrogen", "megajoule", "GLO"),
        _provider(BIOCARBON, "pelletized biocarbon", "kilogram", "GLO"),
        _provider(CHIMNEY, "chimney", "unit", "GLO"),
        _provider(HYDROGEN, HYDROGEN, "kilogram", "GLO"),
    ]


def _consumer(name: str, location: str, exchanges: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "name": name,
        "reference product": "nickel",
        "location": location,
        "unit": "kilogram",
        "database": "fg",
        "code": f"{name}|{location}",
        "exchanges": [{"type": "production", "name": name, "amount": 1.0}, *exchanges],
    }


def _foreground() -> list[dict[str, Any]]:
    purification = [
        _input(COAL_HEAT, HEAT_PRODUCT, "megajoule", 10.0, "RoW"),  # H2 only
        _input(COKE_HEAT, HEAT_PRODUCT, "megajoule", 6.0, "RoW"),  # biobased only
        _input(COGEN_HEAT, HEAT_PRODUCT, "megajoule", 4.0, "RoW"),  # H2 only
        _input(NO_REDUCTANT_HEAT, HEAT_PRODUCT, "megajoule", 3.0, "RoW"),  # H2 only
        _input(COAL_GAS, "coal gas", "megajoule", 5.0, "RoW"),  # decoy: coal gas
        _input(COAL_ELECTRICITY, "electricity, high voltage", "kilowatt hour", 3.0, "ID"),
        _input(NG_HEAT, "heat, district or industrial, natural gas", "megajoule", 8.0, "RoW"),
        _input(HARD_COAL, "hard coal", "kilogram", 2.0, "RoW"),  # direct input: H2 only
        _input(COKE, "coke", "megajoule", 4.0, "GLO"),  # direct input: biobased only
        _co2(100.0),  # covers the biocarbon carbon content, so no CO2 is added
    ]
    ferro = [
        _input(COAL_HEAT, HEAT_PRODUCT, "megajoule", 5.0, "RoW"),  # biobased only
        _input(NO_REDUCTANT_HEAT, HEAT_PRODUCT, "megajoule", 3.0, "RoW"),  # no coal input
        _input(COKE_HEAT, HEAT_PRODUCT, "megajoule", 2.0, "RoW"),  # biobased only
        _input(NG_HEAT, "heat, district or industrial, natural gas", "megajoule", 4.0, "RoW"),
        _input(HARD_COAL, "hard coal", "kilogram", 3.0, "RoW"),  # direct input: biobased only
        _input(COKE, "coke", "megajoule", 1.0, "GLO"),  # biobased only
        _co2(100.0),
    ]
    return [
        _consumer(CONSUMER, "ID", purification),
        _consumer(FERRO, "ID", ferro),
        _consumer(CONSUMER_2, "ID", [_input(COAL_HEAT, HEAT_PRODUCT, "megajoule", 2.0, "RoW")]),
        _consumer(CONCENTRATION, "ID", [_input(COAL_HEAT, HEAT_PRODUCT, "megajoule", 7.0, "RoW")]),
    ]


def _parameters(*names: str) -> dict[str, dict[str, float]]:
    return {name: {"value": D} for name in names}


def _amounts(activities: list[dict[str, Any]]) -> dict[tuple[str, str], float]:
    """Summed amount per (activity name, exchange name), production exchanges left out."""
    amounts: dict[tuple[str, str], float] = {}
    for activity in activities:
        for exchange in activity["exchanges"]:
            if exchange["type"] != "production":
                key = (activity["name"], exchange["name"])
                amounts[key] = amounts.get(key, 0.0) + exchange["amount"]
    return amounts


def _run_on(
    before: list[dict[str, Any]], *parameter_names: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return the given foreground and a copy of it after applying the parameters."""
    clear_lookup_caches()
    after = apply_parameters(copy.deepcopy(before), _parameters(*parameter_names), _background())
    return before, after


def _run(*parameter_names: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return the foreground before and after applying the parameters."""
    return _run_on(_foreground(), *parameter_names)


def _changes(before, after) -> dict[tuple[str, str], float]:
    """Amounts of all foreground exchanges that changed or were added, new value."""
    old, new = _amounts(before), _amounts(after[: len(before)])
    return {key: amount for key, amount in new.items() if old.get(key) != amount}


def test_h2_replaces_natural_gas_and_coal_heat_but_not_coke_or_ferro_coal():
    before, after = _run(H2)
    generic = _changes_of(CONSUMER, before, after)
    ferro = _changes_of(FERRO, before, after)

    assert len(after) == len(before)  # no heat dataset is copied
    # Natural gas heat, coal and co-generation heat and direct hard coal go to hydrogen.
    assert generic[NG_HEAT] == 8.0 * (1 - D)
    assert generic[COAL_HEAT] == 10.0 * (1 - D)
    assert generic[HARD_COAL] == 2.0 * (1 - D)
    assert generic[H2_HEAT] == (8.0 + 10.0 + 3.0 + 4.0) * D
    assert generic[HYDROGEN] > 0
    assert generic[COGEN_HEAT] == 4.0 * (1 - D)
    # Coke, coal gas and coal electricity stay.
    assert not set(generic) & {COKE_HEAT, COKE, COAL_GAS, COAL_ELECTRICITY}
    # Ferro/RKEF activities only get natural gas heat replaced.
    assert ferro[NG_HEAT] == 4.0 * (1 - D)
    assert ferro[H2_HEAT] == 4.0 * D
    assert not set(ferro) & {COAL_HEAT, HARD_COAL, COKE_HEAT, COKE}


def test_biobased_reductant_moves_coke_everywhere_and_coal_only_in_ferro():
    before, after = _run(BIOBASED)
    generic = _changes_of(CONSUMER, before, after)
    ferro = _changes_of(FERRO, before, after)

    # Generic activities: coke heat and direct coke only.
    assert generic[COKE_HEAT] == 6.0 * (1 - D)
    assert generic[BIO_COKE_HEAT] == 6.0 * D
    assert generic[COKE] == 4.0 * (1 - D)
    assert generic[BIOCARBON] > 0
    assert not set(generic) & {COAL_HEAT, HARD_COAL, BIO_COAL_HEAT}
    # Ferro/RKEF activities: coal and coke, heat and direct input.
    assert ferro[COAL_HEAT] == 5.0 * (1 - D)
    assert ferro[BIO_COAL_HEAT] == 5.0 * D
    assert ferro[HARD_COAL] == 3.0 * (1 - D)
    assert ferro[BIOCARBON] > 0
    assert ferro[COKE_HEAT] == 2.0 * (1 - D)
    assert ferro[BIO_COKE_HEAT] == 2.0 * D
    assert ferro[COKE] == 1.0 * (1 - D)
    # The coal heat of a second ferro activity reuses the copy.
    assert _changes_of(CONSUMER_2, before, after) == {
        COAL_HEAT: 2.0 * (1 - D),
        BIO_COAL_HEAT: 2.0 * D,
    }


def test_biobased_heat_copy_replaces_coal_and_keeps_the_rest():
    before, after = _run(BIOBASED)
    copies = {a["name"]: a for a in after[len(before) :]}

    # One copy per heat dataset, reused by the second consumer.
    assert set(copies) == {BIO_COAL_HEAT, BIO_COKE_HEAT}
    coal_copy = copies[BIO_COAL_HEAT]
    assert coal_copy["reference product"] == HEAT_PRODUCT
    assert coal_copy["code"] != f"{COAL_HEAT}|RoW"

    amounts = {e["name"]: e["amount"] for e in coal_copy["exchanges"] if e["type"] != "biosphere"}
    assert amounts[HARD_COAL] == 0.0
    assert amounts[BIOCARBON] == pytest.approx(0.045)
    assert amounts[CHIMNEY] == 1e-9  # infrastructure is kept

    # Coke in MJ becomes biocarbon in kg through the energy content of coke.
    coke_amounts = {e["name"]: e["amount"] for e in copies[BIO_COKE_HEAT]["exchanges"]}
    assert coke_amounts[COKE] == 0.0
    assert coke_amounts[BIOCARBON] > 0


def test_biobased_reductant_does_not_change_the_background():
    clear_lookup_caches()
    background = _background()
    original = copy.deepcopy(background)
    apply_parameters(_foreground(), _parameters(BIOBASED), background)

    assert background == original


def test_decoys_without_coal_input_warn_or_stay_unchanged(capsys):
    before, after = _run(BIOBASED)
    changed = {name for _, name in _changes(before, after)}

    # Co-generation, coal gas, coal electricity (kWh) and the heat without coal input stay.
    assert not changed & {COAL_GAS, COAL_ELECTRICITY, NO_REDUCTANT_HEAT}
    # The coal heat in a concentration activity is outside the stages of the parameter.
    assert (CONCENTRATION, COAL_HEAT) not in _changes(before, after)
    assert f"skipped heat exchange '{NO_REDUCTANT_HEAT}'" in capsys.readouterr().out


def test_both_parameters_split_the_heat_between_them():
    before, after = _run(H2, BIOBASED)
    generic = _changes_of(CONSUMER, before, after)
    ferro = _changes_of(FERRO, before, after)

    # Generic: coal and gas heat go to hydrogen, coke heat to biocarbon.
    assert generic[H2_HEAT] == (8.0 + 10.0 + 3.0 + 4.0) * D
    assert generic[COAL_HEAT] == 10.0 * (1 - D)
    assert generic[COKE_HEAT] == 6.0 * (1 - D)
    assert generic[BIO_COKE_HEAT] == 6.0 * D
    # Ferro: coal and coke heat go to biocarbon, only natural gas heat to hydrogen.
    assert ferro[COAL_HEAT] == 5.0 * (1 - D)
    assert ferro[BIO_COAL_HEAT] == 5.0 * D
    assert ferro[H2_HEAT] == 4.0 * D
    changes = _changes(before, after)
    assert not [k for k in changes if "hydrogen" in k[1] and k[1] not in {H2_HEAT, HYDROGEN}]


def test_created_activities_are_collected_for_the_superstructure():
    clear_lookup_caches()
    scenarios = {"low": _parameters(BIOBASED), "high": _parameters(BIOBASED, H2)}
    created = collect_created_activities(_foreground(), scenarios, _background())

    assert {a["name"] for a in created} == {BIO_COAL_HEAT, BIO_COKE_HEAT}


EXCLUDED_ACTIVITIES = [
    "Anode production, refining step",
    "Synthetic graphite purification and refining",
    "Zinc electrolysis, refining step",
    "Zinc sintering, refining step",
]
CONTROL = "Nickel (Ni) purification, coke"  # same exchanges, activity not excluded


def test_biobased_reductant_skips_anode_graphite_electrolysis_and_sintering() -> None:
    """Coke inputs of excluded activities stay untouched; the control activity is modified."""
    clear_lookup_caches()
    before = [
        _consumer(name, "ID", [_input(COKE, "coke", "megajoule", 4.0, "GLO")])  # own exchange each
        for name in [*EXCLUDED_ACTIVITIES, CONTROL]
    ]
    after = apply_parameters(copy.deepcopy(before), _parameters(BIOBASED), _background())

    changed_activities = {activity for activity, _ in _changes(before, after)}

    assert changed_activities == {CONTROL}  # control proves the setup is able to change coke


LI_CARBONATE = "[P] Li carbonate (Li2CO3) production"
RKEF_CONTROL = "Nickel (Ni) smelting, RKEF"  # "smelting" is a purification alias


def _li_carbonate_foreground() -> list[dict[str, Any]]:
    """Li carbonate with coal heat and hard coal inputs, plus a nickel RKEF control with the same coal heat."""
    li_inputs = [
        _input(COAL_HEAT, HEAT_PRODUCT, "megajoule", 10.0, "RoW"),
        _input(HARD_COAL, "hard coal", "kilogram", 2.0, "RoW"),
    ]
    return [
        _consumer(LI_CARBONATE, "CN", li_inputs),
        _consumer(RKEF_CONTROL, "ID", [_input(COAL_HEAT, HEAT_PRODUCT, "megajoule", 10.0, "RoW")]),
    ]


def _changes_of(
    activity: str, before: list[dict[str, Any]], after: list[dict[str, Any]]
) -> dict[str, float]:
    """Changed or added exchange amounts of one activity, keyed by exchange name."""
    return {
        name: amount for (act, name), amount in _changes(before, after).items() if act == activity
    }


def test_li_carbonate_coal_heat_goes_to_h2_not_to_biobased() -> None:
    before, after = _run_on(_li_carbonate_foreground(), H2, BIOBASED)
    li_changes = _changes_of(LI_CARBONATE, before, after)

    # Coal heat is split by hydrogen heat, hard coal by hydrogen.
    assert li_changes[COAL_HEAT] == 10.0 * (1 - D)
    assert li_changes[H2_HEAT] == 10.0 * D
    assert li_changes[HARD_COAL] == 2.0 * (1 - D)
    assert li_changes[HYDROGEN] > 0
    # Nothing is substituted by biocarbon or routed to a bio-based heat copy.
    assert not set(li_changes) & {BIOCARBON, BIO_COAL_HEAT, BIO_COKE_HEAT}


def test_biobased_alone_leaves_li_carbonate_coal_and_coke_unchanged() -> None:
    before, after = _run_on(_li_carbonate_foreground(), BIOBASED)

    assert _changes_of(LI_CARBONATE, before, after) == {}
    # The control proves that the setup is able to trigger biobased reductant.
    assert _changes_of(RKEF_CONTROL, before, after)[BIO_COAL_HEAT] == 10.0 * D


def test_supplier_is_read_from_a_brightway_background(fg_activities):
    smelting = next(a for a in fg_activities if a["name"] == "Nickel (Ni) smelting, RKEF")
    heat = next(e for e in smelting["exchanges"] if e["name"] == COAL_HEAT)

    supplier = find_supplier_dataset(fg_activities, BG_DB, heat)

    assert (supplier["name"], supplier["location"]) == (COAL_HEAT, "RoW")
    assert [e["type"] for e in supplier["exchanges"]] == ["production"]
