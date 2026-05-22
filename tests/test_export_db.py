from unittest.mock import patch

import pytest

from simplm_parametrization.load.export_db import _find_input_values, _validate_production_exchanges


def test_find_input_values_accepts_product_field_on_exchange():
    activities = [
        {
            "name": "foreground activity",
            "database": "fg",
            "code": "fg-1",
            "exchanges": [
                {
                    "name": "electricity",
                    "product": "kilowatt hour",
                    "location": "GLO",
                }
            ],
        }
    ]
    background_activities = [
        {
            "name": "electricity",
            "reference product": "kilowatt hour",
            "location": "GLO",
            "database": "ecoinvent",
            "code": "bg-1",
        }
    ]

    with patch("simplm_parametrization.load.export_db.bd.Database", return_value=background_activities):
        result = _find_input_values(activities, "ecoinvent")

    assert result[0]["exchanges"][0]["input"] == ("ecoinvent", "bg-1")


def test_find_input_values_accepts_product_field_on_background_activity():
    activities = [
        {
            "name": "foreground activity",
            "database": "fg",
            "code": "fg-1",
            "exchanges": [
                {
                    "name": "steam",
                    "reference product": "megajoule",
                    "location": "RER",
                }
            ],
        }
    ]
    background_activities = [
        {
            "name": "steam",
            "product": "megajoule",
            "location": "RER",
            "database": "ecoinvent",
            "code": "bg-2",
        }
    ]

    with patch("simplm_parametrization.load.export_db.bd.Database", return_value=background_activities):
        result = _find_input_values(activities, "ecoinvent")

    assert result[0]["exchanges"][0]["input"] == ("ecoinvent", "bg-2")


def test_find_input_values_raises_when_reference_product_alias_is_missing():
    activities = [
        {
            "name": "foreground activity",
            "database": "fg",
            "code": "fg-1",
            "exchanges": [
                {
                    "name": "steam",
                    "location": "RER",
                }
            ],
        }
    ]

    with patch("simplm_parametrization.load.export_db.bd.Database", return_value=[]):
        with pytest.raises(ValueError, match="reference product/product"):
            _find_input_values(activities, "ecoinvent")


def test_validate_production_exchanges_raises_with_activity_details():
    activities = [
        {
            "name": "valid activity",
            "database": "fg",
            "code": "ok-1",
            "exchanges": [{"type": "production", "amount": 1}],
        },
        {
            "name": "invalid activity",
            "database": "fg",
            "code": "bad-1",
            "exchanges": [{"type": "technosphere", "amount": 1}],
        },
    ]

    with pytest.raises(ValueError, match="invalid activity"):
        _validate_production_exchanges(activities)