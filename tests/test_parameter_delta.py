"""Tests for applying parameters as the difference between scenario value and default."""

import pytest

from simpl_minerals.transform.parametrization import apply_parameters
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
