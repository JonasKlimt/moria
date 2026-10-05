"""Shared machinery of the handlers: finding providers, adding exchanges and unit conversions."""

import pytest

from simpl_minerals.transform.handlers import apply_biobased_reductant
from simpl_minerals.utils.db_modification_utils import (
    add_exchange_from_background,
    add_exchange_from_background_or_additional,
    clear_lookup_caches,
    find_electricity_exchange,
    find_supplying_activity,
)
from simpl_minerals.utils.energy_conversion_utils import convert_energy
from simpl_minerals.utils.mol_conversion_utils import convert_mol
from simpl_minerals.utils.ore_grade_utils import calculate_ore_grade_scaling


@pytest.fixture(autouse=True)
def _fresh_caches():
    clear_lookup_caches()


def _dataset(name, product, location, database="bg", unit="kilowatt hour"):
    return {
        "name": name,
        "reference product": product,
        "location": location,
        "unit": unit,
        "database": database,
        "code": f"{name}|{location}",
        "exchanges": [],
    }


def _technosphere(name, amount=1.0, location="GLO"):
    return {"name": name, "type": "technosphere", "amount": amount, "location": location}


def _activity(location="ID", exchanges=()):
    return {"name": "consumer", "location": location, "exchanges": list(exchanges)}


# --- finding a background provider ---

ELECTRICITY = "electricity, high voltage"
BACKGROUND = [
    _dataset("electricity production, hard coal", ELECTRICITY, "ID"),  # not a market
    _dataset("market for electricity, high voltage", ELECTRICITY, "ID"),
    _dataset("market for electricity, high voltage", ELECTRICITY, "NC"),
    _dataset("market group for electricity, high voltage", ELECTRICITY, "GLO"),
    _dataset("market for electricity, high voltage", ELECTRICITY, "RoW"),
]


def _provider_location(activity_location, exchange_location="RoW"):
    activity = _activity(activity_location)
    new = add_exchange_from_background(
        BACKGROUND,
        activity,
        _technosphere("market for diesel", location=exchange_location),
        parameter_name="test",
        product_names=ELECTRICITY,
        amount=2.0,
    )
    assert activity["exchanges"] == [new]
    return new["location"], new["name"]


def test_provider_at_the_activity_location_is_preferred():
    assert _provider_location("ID") == ("ID", "market for electricity, high voltage")


def test_market_is_preferred_over_a_producer():
    # The hard coal producer in ID comes first in the background but is not a market.
    assert _provider_location("ID")[1].startswith("market")


def test_exchange_location_is_tried_after_the_activity_location():
    assert _provider_location("CL", exchange_location="NC")[0] == "NC"


def test_global_markets_are_the_fallback():
    # World, GLO, RoW: the GLO market group comes before RoW.
    assert _provider_location("CL", exchange_location="CL")[0] == "GLO"


def test_new_exchange_is_linked_to_the_provider():
    activity = _activity("ID")
    new = add_exchange_from_background(
        BACKGROUND, activity, _technosphere("x"), parameter_name="test", product_names=ELECTRICITY
    )
    assert new["input"] == ("bg", "market for electricity, high voltage|ID")
    assert 'parameter "test"' in new["comment"]


def test_missing_provider_raises():
    with pytest.raises(ValueError, match="No provider found"):
        add_exchange_from_background(
            BACKGROUND, _activity(), _technosphere("x"), parameter_name="t", product_names="steam"
        )


# --- background, then additional inventories ---

SUBSTITUTE = "flotation and mechanical dewatering of slurry"


def _add_substitute(activity, activities, background, amount=3.0):
    add_exchange_from_background_or_additional(
        bg_db=background,
        activity=activity,
        exchange=activity["exchanges"][0],
        activities=activities,
        amount=amount,
        parameter_name="test",
        product_name="water, recovered from slurry",
        producer_name=SUBSTITUTE,
        location="GLO",
    )


def test_substitute_comes_from_additional_inventories_when_background_lacks_it():
    additional = _dataset(SUBSTITUTE, "water, recovered from slurry", "GLO", "additional")
    activity = _activity(exchanges=[_technosphere("market group for tap water")])
    _add_substitute(activity, [activity, additional], BACKGROUND)

    added = activity["exchanges"][-1]
    assert (added["name"], added["database"], added["amount"]) == (SUBSTITUTE, "additional", 3.0)


def test_substitute_comes_from_the_background_when_available():
    background = BACKGROUND + [_dataset(SUBSTITUTE, "water, recovered from slurry", "GLO")]
    activity = _activity(exchanges=[_technosphere("market group for tap water")])
    _add_substitute(activity, [activity], background)
    assert activity["exchanges"][-1]["database"] == "bg"


def test_existing_substitute_exchange_is_increased_not_duplicated():
    activity = _activity(
        exchanges=[_technosphere("market group for tap water"), _technosphere(SUBSTITUTE, 1.0)]
    )
    _add_substitute(activity, [activity], BACKGROUND)
    assert [exc["amount"] for exc in activity["exchanges"]] == [1.0, 4.0]


def test_missing_substitute_raises():
    activity = _activity(exchanges=[_technosphere("market group for tap water")])
    with pytest.raises(ValueError, match="Producer activity not found"):
        _add_substitute(activity, [activity], BACKGROUND)


# --- finding exchanges and suppliers in the foreground ---


def test_electricity_exchange_priority_is_high_then_medium_then_low_voltage():
    low = _technosphere("market for electricity, low voltage")
    medium = _technosphere("market for electricity, medium voltage")
    high = _technosphere("market for electricity, high voltage")
    assert find_electricity_exchange(_activity(exchanges=[low, medium, high])) is high
    assert find_electricity_exchange(_activity(exchanges=[low, medium])) is medium
    assert find_electricity_exchange(_activity(exchanges=[_technosphere("diesel")])) is None


def test_supplier_is_found_by_input_key_then_by_name_and_location():
    electrolysis = {"name": "[R] Electrolysis", "location": "RER", "reference product": "Al",
                    "database": "fg", "code": "e1"}  # fmt: skip
    other = dict(electrolysis, location="CN", code="e2")
    activities = [electrolysis, other]

    by_key = {"name": "anything", "input": ("fg", "e2")}
    by_name = {"name": "[R] Electrolysis", "location": "RER", "product": "Al"}
    assert find_supplying_activity(activities, by_key) is other
    assert find_supplying_activity(activities, by_name) is electrolysis
    assert (
        find_supplying_activity(activities, {"name": "[R] Electrolysis", "location": "US"}) is None
    )


# --- conversions ---


def test_energy_conversion():
    assert convert_energy("diesel", "kilogram", 1.0, "diesel", "liter") == pytest.approx(
        11.8 / 9.8
    )
    assert convert_energy("natural gas", "cubic meter", 1.0, "hydrogen", "kilogram") == (
        pytest.approx(10.5 / 33.33)
    )


def test_mol_conversion_keeps_the_amount_of_substance():
    # 28 kg CO and 44 kg CO2 are both one kmol
    assert convert_mol("carbon monoxide", "carbon dioxide", 28.0) == pytest.approx(44.0)
    assert convert_mol("carbon dioxide", "carbon", 44.0) == pytest.approx(12.0)


@pytest.mark.parametrize(
    ("b", "scenario", "default", "expected"),
    [
        (-1.0, 0.01, 0.02, 2.0),  # half the ore grade, double the energy
        (-0.5, 0.01, 0.04, 2.0),
        (-1.0, 0.02, 0.02, 1.0),
    ],
)
def test_ore_grade_scaling(b, scenario, default, expected):
    assert calculate_ore_grade_scaling(1.0, b, scenario, default) == pytest.approx(expected)


# --- biobased reductant: CO2 top-up ---

BIOCARBON = _dataset("pelletized biocarbon production", "pelletized biocarbon", "GLO", "add",
                     "kilogram")  # fmt: skip
CO2_UPTAKE = 3.673  # PELLETIZED_BIOCARBON_CO2_UPTAKE, kg CO2 per kg biocarbon


def _co2(amount, name="Carbon dioxide, fossil"):
    return {"name": name, "type": "biosphere", "unit": "kilogram", "categories": ("air",),
            "amount": amount, "input": ("bio", name)}  # fmt: skip


def _reduce(activity, activities, *exchange_indices):
    for index in exchange_indices:
        apply_biobased_reductant(
            activity, activity["exchanges"][index], activities, 0.5, [], parameter_name="b"
        )


def _reductant_activity(*biosphere):
    exchanges = [
        {"name": "market for coke", "type": "technosphere", "unit": "kilogram", "amount": 10.0},
        {
            "name": "market for hard coal",
            "type": "technosphere",
            "unit": "kilogram",
            "amount": 10.0,
        },
        *biosphere,
    ]
    return {"name": "smelting", "location": "GLO", "exchanges": exchanges}


def test_co2_is_not_added_when_existing_emissions_cover_the_biocarbon():
    activity = _reductant_activity(_co2(50.0))
    _reduce(activity, [activity, BIOCARBON], 0, 1)
    assert activity["exchanges"][2]["amount"] == 50.0


def test_co2_is_topped_up_to_the_carbon_of_all_reductants():
    """Two reductants: the top-up covers the SUM of both biocarbon additions."""
    activity = _reductant_activity(_co2(10.0))
    _reduce(activity, [activity, BIOCARBON], 0, 1)
    assert activity["exchanges"][2]["amount"] == pytest.approx(2 * 5.0 * CO2_UPTAKE)


def test_co_counts_as_co2_with_the_molar_mass_ratio():
    co = _co2(7.0, name="Carbon monoxide, fossil")  # 7 kg CO = 11 kg CO2
    activity = _reductant_activity(_co2(10.0), co)
    _reduce(activity, [activity, BIOCARBON], 0, 1)
    co2_needed = 2 * 5.0 * CO2_UPTAKE
    assert activity["exchanges"][2]["amount"] == pytest.approx(co2_needed - 11.0)


def test_co2_exchange_is_created_when_missing():
    template_holder = {"name": "other", "location": "GLO", "exchanges": [_co2(0.1)]}
    activity = _reductant_activity()
    _reduce(activity, [activity, template_holder, BIOCARBON], 0)

    added = [exc for exc in activity["exchanges"] if exc["type"] == "biosphere"]
    assert len(added) == 1
    assert added[0]["amount"] == pytest.approx(5.0 * CO2_UPTAKE)
