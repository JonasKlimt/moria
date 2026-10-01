"""Tests for applying parameters as the difference between scenario value and default."""

import pytest

from simpl_minerals.transform.handlers import apply_biobased_reductant, model_var
from simpl_minerals.transform.parametrization import apply_parameters
from simpl_minerals.utils.mol_conversion_utils import MolConversionError, convert_mol
from simpl_minerals.utils.parameter_value_utils import resolve_parameter_value


def _activities():
    return [
        {
            "name": "test mineral [M] mining",
            "location": "GLO",
            "exchanges": [
                {
                    "name": "diesel, burned in building machine",
                    "type": "technosphere",
                    "unit": "megajoule",
                    "amount": 10.0,
                }
            ],
        }
    ]


def _entry(value, default, relative=True):
    return {
        "energy efficiency M/C": {
            "value": value,
            "default": default,
            "location": None,
            "relative_to_default": relative,
        }
    }


class TestResolveParameterValue:
    def test_delta_is_scenario_minus_default(self):
        assert resolve_parameter_value("energy efficiency M/C", 0.5, 0.3, True) == pytest.approx(0.2)

    def test_blank_default_counts_as_zero(self):
        assert resolve_parameter_value("energy efficiency M/C", 0.4, None, True) == pytest.approx(0.4)
        assert resolve_parameter_value("energy efficiency M/C", 0.4, float("nan"), True) == pytest.approx(0.4)

    def test_equal_to_default_is_inactive(self):
        assert resolve_parameter_value("energy efficiency M/C", 0.3, 0.3, True) is None

    def test_below_default_is_clipped_with_warning(self, capsys):
        assert resolve_parameter_value("energy efficiency M/C", 0.1, 0.3, True) is None
        assert "below its default" in capsys.readouterr().out

    def test_blank_value_is_inactive(self):
        assert resolve_parameter_value("energy efficiency M/C", float("nan"), 0.3, True) is None

    def test_absolute_input_is_unchanged(self):
        assert resolve_parameter_value("energy efficiency M/C", 0.5, 0.3, False) == 0.5

    def test_ore_grade_keeps_absolute_value(self):
        assert resolve_parameter_value("ore grade copper", 0.005, 0.01, True) == 0.005


class TestApplyParametersDelta:
    def test_delta_scales_exchange(self):
        result = apply_parameters(_activities(), _entry(0.5, 0.3), "bg")
        assert result[0]["exchanges"][0]["amount"] == pytest.approx(10.0 * (1 - 0.2))

    def test_scenario_equal_default_no_change(self):
        result = apply_parameters(_activities(), _entry(0.3, 0.3), "bg")
        assert result[0]["exchanges"][0]["amount"] == pytest.approx(10.0)

    def test_scenario_below_default_no_change(self):
        result = apply_parameters(_activities(), _entry(0.1, 0.3), "bg")
        assert result[0]["exchanges"][0]["amount"] == pytest.approx(10.0)

    def test_missing_default_is_zero(self):
        result = apply_parameters(_activities(), _entry(0.4, None), "bg")
        assert result[0]["exchanges"][0]["amount"] == pytest.approx(6.0)

    def test_absolute_input_ignores_default(self):
        result = apply_parameters(_activities(), _entry(0.5, 0.3, relative=False), "bg")
        assert result[0]["exchanges"][0]["amount"] == pytest.approx(5.0)


class TestConvertMol:
    def test_round_trip_recovers_original_amount(self):
        original = 10.0
        as_co = convert_mol("carbon dioxide", "carbon monoxide", original)
        back_to_co2 = convert_mol("carbon monoxide", "carbon dioxide", as_co)
        assert back_to_co2 == pytest.approx(original)

    def test_unknown_substance_raises(self):
        with pytest.raises(MolConversionError):
            convert_mol("carbon dioxide", "unobtainium", 1.0)


def _biobased_producer():
    return {
        "name": "pelletized biocarbon production",
        "reference product": "pelletized biocarbon",
        "location": "GLO",
        "unit": "kilogram",
        "database": "test_db",
        "exchanges": [],
    }


def _coke_activity(coke_amount=10.0, unit="kilogram", extra_exchanges=None):
    exchanges = [
        {
            "name": "market for coke",
            "type": "technosphere",
            "unit": unit,
            "amount": coke_amount,
        }
    ]
    if extra_exchanges:
        exchanges.extend(extra_exchanges)
    return {"name": "test activity", "location": "GLO", "exchanges": exchanges}


def _co2_exchange(amount, categories=("air",)):
    return {
        "name": "Carbon dioxide, fossil",
        "type": "biosphere",
        "unit": "kilogram",
        "categories": categories,
        "amount": amount,
        "input": ("biosphere_db", "co2-code"),
        "database": "biosphere_db",
    }


def _co_exchange(amount, categories=("air",)):
    return {
        "name": "Carbon monoxide, fossil",
        "type": "biosphere",
        "unit": "kilogram",
        "categories": categories,
        "amount": amount,
        "input": ("biosphere_db", "co-code"),
        "database": "biosphere_db",
    }


def _template_holder(categories=("air",)):
    return {
        "name": "some other activity",
        "location": "RoW",
        "exchanges": [
            {
                "name": "Carbon dioxide, fossil",
                "type": "biosphere",
                "unit": "kilogram",
                "categories": categories,
                "amount": 0.001,
                "input": ("biosphere_db", "co2-template-code"),
                "database": "biosphere_db",
            }
        ],
    }


def _expected_final_diff_co2(alternative_amount, existing_co2, existing_co):
    """Replicate the handler's diff calculation from the same building blocks."""
    calc_co2 = alternative_amount * model_var("PELLETIZED_BIOCARBON_CO2_UPTAKE")
    existing_co_as_co2 = convert_mol("carbon monoxide", "carbon dioxide", existing_co)
    return calc_co2 - existing_co2 - existing_co_as_co2


def _two_reductant_activity(coke_amount=10.0, hard_coal_amount=10.0, extra_exchanges=None):
    """An activity with two separate reductant exchanges the handler is called on in turn,
    as apply_parameters() does for every (activity, exchange) match of one parameter."""
    exchanges = [
        {
            "name": "market for coke",
            "type": "technosphere",
            "unit": "kilogram",
            "amount": coke_amount,
        },
        {
            "name": "market for hard coal",
            "type": "technosphere",
            "unit": "kilogram",
            "amount": hard_coal_amount,
        },
    ]
    if extra_exchanges:
        exchanges.extend(extra_exchanges)
    return {"name": "test activity", "location": "GLO", "exchanges": exchanges}


class TestApplyBiobasedReductantEmissionCorrection:
    def test_existing_co2_already_exceeds_calculated_skips_addition(self):
        co2_exchange = _co2_exchange(50.0)
        activity = _coke_activity(extra_exchanges=[co2_exchange])
        activities = [activity, _biobased_producer()]

        apply_biobased_reductant(
            activity=activity,
            exchange=activity["exchanges"][0],
            activities=activities,
            parameter_value=0.3,
            bg_db=[],
            parameter_name="biobased reductant",
        )

        assert co2_exchange["amount"] == pytest.approx(50.0)
        biocarbon = next(
            e for e in activity["exchanges"] if e["name"] == "pelletized biocarbon production"
        )
        assert biocarbon["amount"] == pytest.approx(3.0)

    def test_no_existing_co2_or_co_tops_up_full_calculated_amount(self):
        """Regression test: an activity with *no* existing CO2/CO flows at all (the common
        case in the Lai et al. inventories) must still get the full theoretical biocarbon
        CO2 added, not silently nothing."""
        activity = _coke_activity()
        activities = [activity, _biobased_producer(), _template_holder(("air",))]

        expected = _expected_final_diff_co2(alternative_amount=3.0, existing_co2=0.0, existing_co=0.0)
        calc_co2 = 3.0 * model_var("PELLETIZED_BIOCARBON_CO2_UPTAKE")
        assert expected == pytest.approx(calc_co2)  # no existing flows -> shortfall == full amount

        apply_biobased_reductant(
            activity=activity,
            exchange=activity["exchanges"][0],
            activities=activities,
            parameter_value=0.3,
            bg_db=[],
            parameter_name="biobased reductant",
        )

        new_co2 = next(
            e for e in activity["exchanges"]
            if e.get("type") == "biosphere" and e["name"] == "Carbon dioxide, fossil"
        )
        assert new_co2["amount"] == pytest.approx(expected)

    def test_partial_existing_co_and_co2_tops_up_remaining_shortfall(self):
        co2_exchange = _co2_exchange(5.0)
        co_exchange = _co_exchange(3.0)
        activity = _coke_activity(extra_exchanges=[co2_exchange, co_exchange])
        activities = [activity, _biobased_producer()]

        expected = _expected_final_diff_co2(alternative_amount=3.0, existing_co2=5.0, existing_co=3.0)
        assert expected > 0  # sanity check on the fixture: existing flows don't fully cover it

        apply_biobased_reductant(
            activity=activity,
            exchange=activity["exchanges"][0],
            activities=activities,
            parameter_value=0.3,
            bg_db=[],
            parameter_name="biobased reductant",
        )

        assert co2_exchange["amount"] == pytest.approx(5.0 + expected)

    def test_positive_final_diff_increments_existing_co2_exchange(self):
        co2_exchange = _co2_exchange(1.0)
        co_exchange = _co_exchange(5.0)
        activity = _coke_activity(extra_exchanges=[co2_exchange, co_exchange])
        activities = [activity, _biobased_producer()]

        expected = _expected_final_diff_co2(alternative_amount=3.0, existing_co2=1.0, existing_co=5.0)
        assert expected > 0  # sanity check on the fixture

        apply_biobased_reductant(
            activity=activity,
            exchange=activity["exchanges"][0],
            activities=activities,
            parameter_value=0.3,
            bg_db=[],
            parameter_name="biobased reductant",
        )

        assert co2_exchange["amount"] == pytest.approx(1.0 + expected)

    def test_positive_final_diff_creates_new_exchange_from_exact_template(self):
        co_exchange = _co_exchange(5.0)
        activity = _coke_activity(extra_exchanges=[co_exchange])
        activities = [activity, _biobased_producer(), _template_holder(("air",))]

        expected = _expected_final_diff_co2(alternative_amount=3.0, existing_co2=0.0, existing_co=5.0)
        assert expected > 0  # sanity check on the fixture

        apply_biobased_reductant(
            activity=activity,
            exchange=activity["exchanges"][0],
            activities=activities,
            parameter_value=0.3,
            bg_db=[],
            parameter_name="biobased reductant",
        )

        new_co2 = next(
            e for e in activity["exchanges"]
            if e.get("type") == "biosphere" and e["name"] == "Carbon dioxide, fossil"
        )
        assert new_co2["categories"] == ("air",)
        assert new_co2["input"] == ("biosphere_db", "co2-template-code")
        assert new_co2["amount"] == pytest.approx(expected)

    def test_positive_final_diff_falls_back_to_subcompartment_template(self):
        co_exchange = _co_exchange(5.0)
        activity = _coke_activity(extra_exchanges=[co_exchange])
        subcompartment = ("air", "non-urban air or from high stacks")
        activities = [activity, _biobased_producer(), _template_holder(subcompartment)]

        expected = _expected_final_diff_co2(alternative_amount=3.0, existing_co2=0.0, existing_co=5.0)
        assert expected > 0  # sanity check on the fixture

        apply_biobased_reductant(
            activity=activity,
            exchange=activity["exchanges"][0],
            activities=activities,
            parameter_value=0.3,
            bg_db=[],
            parameter_name="biobased reductant",
        )

        new_co2 = next(
            e for e in activity["exchanges"]
            if e.get("type") == "biosphere" and e["name"] == "Carbon dioxide, fossil"
        )
        assert new_co2["categories"] == subcompartment
        assert new_co2["input"] == ("biosphere_db", "co2-template-code")
        assert new_co2["amount"] == pytest.approx(expected)

    def test_no_template_anywhere_raises(self):
        co_exchange = _co_exchange(5.0)
        activity = _coke_activity(extra_exchanges=[co_exchange])
        activities = [activity, _biobased_producer()]

        with pytest.raises(ValueError):
            apply_biobased_reductant(
                activity=activity,
                exchange=activity["exchanges"][0],
                activities=activities,
                parameter_value=0.3,
                bg_db=[],
                parameter_name="biobased reductant",
            )


class TestApplyBiobasedReductantMultipleExchangesPerActivity:
    """Regression tests for an activity with more than one substituted reductant exchange
    (e.g. coke and hard coal), matching how apply_parameters() calls the handler once per
    matching exchange on the same activity. The fix must accumulate the required CO2 top-up
    across calls (a sum), not collapse to the largest individual call's shortfall (a max)."""

    def test_no_existing_co2_sums_both_reductants_instead_of_taking_the_max(self):
        activity = _two_reductant_activity()
        activities = [activity, _biobased_producer(), _template_holder(("air",))]
        coke_exchange, hard_coal_exchange = activity["exchanges"]

        calc_co2_each = 3.0 * model_var("PELLETIZED_BIOCARBON_CO2_UPTAKE")  # 10kg * 0.3 -> 3kg alt.

        apply_biobased_reductant(
            activity=activity,
            exchange=coke_exchange,
            activities=activities,
            parameter_value=0.3,
            bg_db=[],
            parameter_name="biobased reductant",
        )
        apply_biobased_reductant(
            activity=activity,
            exchange=hard_coal_exchange,
            activities=activities,
            parameter_value=0.3,
            bg_db=[],
            parameter_name="biobased reductant",
        )

        new_co2 = next(
            e for e in activity["exchanges"]
            if e.get("type") == "biosphere" and e["name"] == "Carbon dioxide, fossil"
        )
        # Must be the SUM of both calls' calc_co2, not just the max of the two (a bare 3.0kg
        # alternative_amount per call would wrongly leave this at calc_co2_each instead).
        assert new_co2["amount"] == pytest.approx(2 * calc_co2_each)

    def test_existing_base_below_each_call_but_below_their_sum_still_tops_up_the_shortfall(self):
        """Neither reductant's own calc_co2 individually exceeds the existing base CO2, but
        their sum does -- the case a naive 'subtract what I already added' comparison (checking
        each call only against the base) would still miss."""
        calc_co2_each = 3.0 * model_var("PELLETIZED_BIOCARBON_CO2_UPTAKE")
        base_co2 = calc_co2_each + 1.0  # exceeds one call's calc_co2, but not both summed
        assert base_co2 < 2 * calc_co2_each

        co2_exchange = _co2_exchange(base_co2)
        activity = _two_reductant_activity(extra_exchanges=[co2_exchange])
        activities = [activity, _biobased_producer()]
        coke_exchange, hard_coal_exchange = activity["exchanges"][:2]

        apply_biobased_reductant(
            activity=activity,
            exchange=coke_exchange,
            activities=activities,
            parameter_value=0.3,
            bg_db=[],
            parameter_name="biobased reductant",
        )
        # After the first call alone, the base already covers it -- nothing added yet.
        assert co2_exchange["amount"] == pytest.approx(base_co2)

        apply_biobased_reductant(
            activity=activity,
            exchange=hard_coal_exchange,
            activities=activities,
            parameter_value=0.3,
            bg_db=[],
            parameter_name="biobased reductant",
        )

        assert co2_exchange["amount"] == pytest.approx(2 * calc_co2_each)
