"""Selecting activities and exchanges: material, stage, flow names and categories."""

import pytest

from moria.transform.parametrization import (
    _activity_selectors,
    _extract_flow_targets,
    _load_material_aliases,
    _load_stage_aliases,
    _matches_any_exclusion,
    _matches_any_stage,
    _matches_categories,
    _matches_flow,
    _matches_material,
    _matches_stage,
    _parse_name_expression,
)

STAGES = _load_stage_aliases()
MATERIALS = _load_material_aliases()


# --- material ---


@pytest.mark.parametrize(
    ("activity_name", "material", "expected"),
    [
        ("Al ingot production", "aluminium", True),  # alias " Al " at the start of the name
        ("Coal ingot production", "aluminium", False),  # aliases match at a word start only
        ("Mini ore concentration", "nickel", False),
        ("[M] Nickel (Ni) ore mining (for FeNi)", "nickel laterite", True),  # sub-material
        ("[M] Nickel (Ni) ore mining (for FeNi)", "nickel sulfide", False),
        ("Anything at all", "all", True),
    ],
)
def test_material(activity_name, material, expected):
    assert _matches_material(activity_name, material, MATERIALS) is expected


# --- stage ---


@pytest.mark.parametrize(
    ("activity_name", "stage", "expected"),
    [
        ("[M] Nickel (Ni) ore mining (for FeNi)", "mining", True),  # bracket tag
        ("Copper (Cu) ore mining and concentration", "mining", True),  # plain words
        ("Copper (Cu) ore mining and concentration", "concentration", True),
        ("Nickel (Ni) smelting, RKEF", "purification", True),
        ("[P+R] Ferronickel (FeNi) production - RKEF", "purification", True),
        ("[P+R] Ferronickel (FeNi) production - RKEF", "refining", True),
        ("[P+R] Ferronickel (FeNi) production - RKEF", "mining", False),
        ("Unrelated process using diesel", "all", False),  # "all" needs some stage alias
        ("Nickel (Ni) smelting, RKEF", "all", True),
        ("Al ingot production in Europe", "Al ingot production", True),  # literal stage
        ("Al ingot production in Europe", "unknown stage", False),
        # " + " is AND, " | " is OR and binds tighter; stage keys expand to their aliases.
        ("Laterite ore mining and FeNi production through RKEF", "FeNi production + RKEF", True),
        ("Laterite ore mining and NiO production through RKEF", "FeNi production + RKEF", False),
        ("[P+R] Ferronickel (FeNi) production - RKEF", "purification + RKEF", True),
        ("[M] Nickel ore mining (RKEF)", "purification + RKEF", False),
    ],
)
def test_stage(activity_name, stage, expected):
    assert _matches_stage(activity_name, stage, STAGES) is expected


def test_name_expression_grouping():
    assert _parse_name_expression("A | b + C") == (("a", "b"), ("c",))
    assert _parse_name_expression("[P+R] + RKEF") == (("[p+r]",), ("rkef",))  # "+" w/o spaces


# --- flow name, exclusion and category ---


@pytest.mark.parametrize(
    ("exchange_name", "selector", "expected"),
    [
        ("market for diesel", "diesel", True),
        ("market for petrol", "diesel", False),
        ("anything", "all", True),
        ("[P+R] Ferronickel (FeNi) production - RKEF", "FeNi | ferronickel + RKEF", True),
        ("[P+R] Nickel oxide (NiO) production - RKEF", "FeNi | ferronickel + RKEF", False),
    ],
)
def test_flow_name(exchange_name, selector, expected):
    assert _matches_flow(exchange_name, selector) is expected


def test_exclusion_supports_expressions():
    assert _matches_any_exclusion("heat, from coal", ["coal + heat"])
    assert not _matches_any_exclusion("hard coal", ["coal + heat"])


@pytest.mark.parametrize(
    ("categories", "expected"),
    [
        (("natural resource", "in ground"), True),
        (("Natural Resource", "in water"), True),  # case-insensitive
        (("air",), False),  # "Water" emission to air
        (None, False),  # technosphere exchange
    ],
)
def test_category_filter(categories, expected):
    assert _matches_categories({"categories": categories}, ["natural resource"]) is expected


def test_empty_category_filter_matches_everything():
    assert _matches_categories({"categories": ("air",)}, [])


def test_flow_targets_read_typed_blocks():
    spec = {
        "technosphere exchange": {
            "names_included": ["tap water"],
            "names_excluded": ["Reverse osmosis"],
        },
        "biosphere exchange": {
            "names_included": "water",
            "categories_included": ["Natural resource"],
        },
    }
    assert _extract_flow_targets(spec) == [
        ("technosphere", "tap water", ["reverse osmosis"], []),
        ("biosphere", "water", [], ["natural resource"]),
    ]


# --- activity selectors ---


def test_activity_selectors_read_included_and_excluded():
    spec = {"activity": {"names_included": ["purification"], "names_excluded": "anode"}}
    assert _activity_selectors(spec) == (["purification"], ["anode"])


@pytest.mark.parametrize("old_key", ["stage", "technosphere", "biosphere", "production"])
def test_activity_selectors_reject_renamed_keys(old_key):
    spec = {"activity": {"names_included": ["mining"]}, old_key: "all"}
    with pytest.raises(ValueError, match=old_key):
        _activity_selectors(spec)


def test_activity_selectors_need_names_included():
    with pytest.raises(ValueError, match="names_included"):
        _activity_selectors({"activity": {"names_excluded": ["anode"]}})


@pytest.mark.parametrize(
    ("activity_name", "excluded", "expected"),
    [
        ("Anode production", ["anode"], True),
        ("Nickel purification", ["anode"], False),
        ("Nickel purification", [], False),  # nothing excluded
        ("Synthetic graphite refining", ["anode", "synthetic graphite"], True),
        ("Nickel refining for steel", ["refining + steel"], True),  # expression
        ("Nickel purification", ["purification"], True),  # stage key expands to its aliases
    ],
)
def test_matches_any_stage(activity_name, excluded, expected):
    assert _matches_any_stage(activity_name, excluded, STAGES) is expected
