"""Tests for name-selector expressions and the H2 plasma reduction / low consumable anode parameters."""

import pytest

from simpl_minerals.transform.handlers import model_var
from simpl_minerals.transform.parametrization import (
    _load_stage_aliases,
    _matches_any_exclusion,
    _matches_flow,
    _matches_stage,
    _parse_name_expression,
    apply_parameters,
)
from simpl_minerals.utils import db_modification_utils

HPSR_NAME = (
    "Purification and refining of ferronickel (FeNi) - hydrogen-plasma smelting reduction (HPSR)"
)
RKEF_NAME = "[P+R] Ferronickel (FeNi) production - Rotary-Kiln Electric Furnace (RKEF)"
ANODE_USAGE_NAME = "Low consumable anode usage per 1kg of Al ingot"


def _production(name, amount=1.0, unit="kilogram"):
    return {"name": name, "type": "production", "amount": amount, "unit": unit}


def _technosphere(name, amount, code, location="CO", unit="kilogram"):
    return {
        "name": name,
        "type": "technosphere",
        "amount": amount,
        "unit": unit,
        "location": location,
        "input": ("fg", code),
    }


def _additional_inventory(name, product, unit):
    return {
        "name": name,
        "reference product": product,
        "location": "GLO",
        "unit": unit,
        "database": "additional",
        "code": name,
        "exchanges": [_production(name, unit=unit)],
    }


def _feni_route(name, rkef_amount):
    return {
        "name": name,
        "location": "CO",
        "database": "fg",
        "code": name,
        "exchanges": [_production(name), _technosphere(RKEF_NAME, rkef_amount, "rkef")],
    }


def _ingot(name, location, electrolysis_code="electrolysis", with_electrolysis=True, production=1.0):
    exchanges = [
        _production(name, production),
        _technosphere("[P] Anode/Paste production", 0.5, "anode", location),
    ]
    if with_electrolysis:
        exchanges.append(_technosphere("[R] Electrolysis", 1.0, electrolysis_code, location))
    return {"name": name, "location": location, "database": "fg", "code": name, "exchanges": exchanges}


def _electrolysis(code="electrolysis", location="Europe"):
    return {
        "name": "[R] Electrolysis",
        "reference product": "Liquid aluminium (Al)",
        "location": location,
        "database": "fg",
        "code": code,
        "exchanges": [
            _production("[R] Electrolysis"),
            _technosphere(
                "market group for electricity, medium voltage", 15.0, "elec", "RER", "kilowatt hour"
            ),
            {
                "name": "Carbon dioxide, fossil",
                "type": "biosphere",
                "categories": ("air",),
                "amount": 1.0,
                "unit": "kilogram",
            },
        ],
    }


def _anode_usage():
    return _additional_inventory(ANODE_USAGE_NAME, "Low consumable anode usage", "unit")


def _find(activity, name):
    return next(exch for exch in activity["exchanges"] if exch["name"] == name)


class TestNameExpression:
    def test_and_or_grouping(self):
        assert _parse_name_expression("A | b + C") == (("a", "b"), ("c",))

    def test_plus_without_spaces_is_part_of_term(self):
        assert _parse_name_expression("[P+R] + RKEF") == (("[p+r]",), ("rkef",))

    def test_plain_flow_name_behaves_as_substring(self):
        assert _matches_flow("market for diesel", "diesel")
        assert not _matches_flow("market for petrol", "diesel")
        assert _matches_flow("anything", "all")

    def test_flow_expression_requires_all_groups(self):
        expression = "FeNi | ferronickel + RKEF | rotary-kiln electric furnace"
        assert _matches_flow(RKEF_NAME, expression)
        assert not _matches_flow("[P+R] Nickel oxide (NiO) production - RKEF", expression)

    def test_exclusion_supports_expressions(self):
        assert _matches_any_exclusion("heat, from coal", ["coal + heat"])
        assert not _matches_any_exclusion("hard coal", ["coal + heat"])

    def test_literal_stage_matches_activity_name(self):
        aliases = _load_stage_aliases()
        assert _matches_stage("Al ingot production in Europe", "Al ingot production", aliases)
        assert not _matches_stage("Al ingot production in Europe", "unknown stage", aliases)

    def test_stage_key_in_combination_expands_to_aliases(self):
        aliases = _load_stage_aliases()
        assert _matches_stage(RKEF_NAME, "purification + RKEF", aliases)
        assert not _matches_stage("[M] Nickel ore mining (RKEF)", "purification + RKEF", aliases)


class TestH2PlasmaReductionFeNi:
    def _run(self, value=0.5):
        activities = [
            _feni_route("Laterite ore mining and FeNi production in Colombia through RKEF", 1.0),
            _feni_route(
                "Laterite ore mining and FeNi production in Colombia through RKEF (Ni content)",
                2.857,
            ),
            _feni_route("Laterite ore mining and NiO production in Indonesia through RKEF", 1.0),
            _additional_inventory(HPSR_NAME, "FeNi", "kilogram"),
        ]
        return apply_parameters(activities, {"H2 plasma reduction FeNi": value}, [])

    def test_rkef_is_substituted_by_hpsr(self):
        feni, feni_ni_content, _, _ = self._run()
        for activity, rkef_amount in ((feni, 1.0), (feni_ni_content, 2.857)):
            assert _find(activity, RKEF_NAME)["amount"] == pytest.approx(rkef_amount * 0.5)
            assert _find(activity, HPSR_NAME)["amount"] == pytest.approx(rkef_amount * 0.5)

    def test_production_exchange_is_untouched(self):
        feni = self._run()[0]
        production = feni["exchanges"][0]
        assert production["amount"] == 1.0
        assert "comment" not in production

    def test_other_routes_are_untouched(self):
        nio = self._run()[2]
        assert _find(nio, RKEF_NAME)["amount"] == 1.0
        assert len(nio["exchanges"]) == 2


class TestLowConsumableAnode:
    def test_anode_substitution_and_electrolysis_scaling(self):
        activities = [_ingot("Al ingot production in Europe", "Europe"), _electrolysis(), _anode_usage()]
        ingot, electrolysis, _ = apply_parameters(activities, {"Low consumable anode use": 0.5}, [])

        ratio = model_var("LOW_CONSUMABLE_ANODE_ELECTRICITY_RATIO")
        assert _find(ingot, "[P] Anode/Paste production")["amount"] == pytest.approx(0.25)
        assert _find(ingot, ANODE_USAGE_NAME)["amount"] == pytest.approx(0.5)
        electricity = _find(electrolysis, "market group for electricity, medium voltage")
        assert electricity["amount"] == pytest.approx(15.0 * (1 + 0.5 * (ratio - 1)))
        assert _find(electrolysis, "Carbon dioxide, fossil")["amount"] == pytest.approx(0.5)

    def test_shared_electrolysis_is_scaled_once(self, capsys):
        activities = [
            _ingot("Al ingot production in Europe", "Europe"),
            _ingot("Al ingot production in Africa", "Europe"),
            _electrolysis(),
            _anode_usage(),
        ]
        electrolysis = apply_parameters(activities, {"Low consumable anode use": 0.5}, [])[2]

        ratio = model_var("LOW_CONSUMABLE_ANODE_ELECTRICITY_RATIO")
        electricity = _find(electrolysis, "market group for electricity, medium voltage")
        assert electricity["amount"] == pytest.approx(15.0 * (1 + 0.5 * (ratio - 1)))
        assert "already adjusted" in capsys.readouterr().out

    def test_missing_electrolysis_falls_back_to_production_amount(self, capsys):
        activities = [
            _ingot("Al ingot production in Europe", "Europe", with_electrolysis=False, production=2.0),
            _anode_usage(),
        ]
        ingot = apply_parameters(activities, {"Low consumable anode use": 0.5}, [])[0]

        assert _find(ingot, "[P] Anode/Paste production")["amount"] == pytest.approx(0.25)
        assert _find(ingot, ANODE_USAGE_NAME)["amount"] == pytest.approx(1.0)
        assert "No electrolysis exchange found" in capsys.readouterr().out


class TestLookupCachesAfterGarbageCollection:
    """Lookups must never return dicts from a freed list whose id was reused."""

    @staticmethod
    def _electricity_activity(amount):
        return {
            "name": "electrolysis",
            "exchanges": [
                _production("electrolysis"),
                _technosphere("market group for electricity, medium voltage", amount, "el"),
            ],
        }

    def test_find_electricity_exchange_returns_exchange_of_current_list(self):
        for amount in (1.0, 2.0, 3.0):
            # The previous iteration's activity is freed here, so CPython may hand the
            # new exchanges list the same id and length.
            activity = self._electricity_activity(amount)
            found = db_modification_utils.find_electricity_exchange(activity)
            assert any(found is exch for exch in activity["exchanges"])
            assert found["amount"] == amount

    def test_id_keyed_index_ignores_entry_of_other_list(self):
        stale_db = [_additional_inventory("old", "old product", "kilogram")]
        current_db = [_additional_inventory("new", "new product", "kilogram")]
        # Simulate a freed list whose id and length now match current_db.
        db_modification_utils._ADDITIONAL_PRODUCER_INDEX_CACHE[
            (id(current_db), len(current_db))
        ] = (stale_db, {("old", "old product", "GLO"): stale_db[0]})

        index = db_modification_utils._get_additional_producer_index(current_db)

        assert index == {("new", "new product", "GLO"): current_db[0]}
