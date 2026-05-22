from simplm_parametrization.extract.extract_additional_lcis import (
    _filter_activities_by_parameters,
    _remove_activities_existing_in_background,
)


def test_filter_keeps_mine_electrification_sheet_when_equipment_electrification_active():
    additional_activities = [
        {"name": "a", "worksheet name": "mine electrification"},
        {"name": "b", "worksheet name": "tailings bioleaching"},
        {"name": "c", "worksheet name": "metadata"},
    ]

    params = {
        "electrification of equipment": {"value": 0.5, "default": 0},
        "mine electrification": {"value": 0, "default": 0},
        "tailings bioleaching": {"value": 0, "default": 0},
    }

    filtered = _filter_activities_by_parameters(additional_activities, params)
    names = {item["name"] for item in filtered}

    assert "a" in names
    assert "b" not in names
    assert "c" in names


def test_filter_drops_mine_electrification_when_not_required_and_zero():
    additional_activities = [
        {"name": "a", "worksheet name": "mine electrification"},
    ]

    params = {
        "electrification of equipment": {"value": 0, "default": 0},
        "mine electrification": {"value": 0, "default": 0},
    }

    filtered = _filter_activities_by_parameters(additional_activities, params)

    assert filtered == []


def test_remove_activities_existing_in_background_drops_duplicates():
    additional_activities = [
        {
            "name": "treatment of sulfidic tailings, generic, backfilling",
            "reference product": "sulfidic tailings, generic",
            "location": "GLO",
        },
        {
            "name": "treatment of sulfidic tailings, generic, bioleaching",
            "reference product": "sulfidic tailings, generic",
            "location": "GLO",
        },
    ]
    bg_db = [
        {
            "name": "treatment of sulfidic tailings, generic, backfilling",
            "reference product": "sulfidic tailings, generic",
            "location": "GLO",
        }
    ]

    filtered = _remove_activities_existing_in_background(additional_activities, bg_db)

    assert len(filtered) == 1
    assert filtered[0]["name"] == "treatment of sulfidic tailings, generic, bioleaching"


def test_remove_activities_existing_in_background_keeps_non_duplicates():
    additional_activities = [
        {
            "name": "treatment of sulfidic tailings, generic, backfilling",
            "reference product": "sulfidic tailings, generic",
            "location": "RER",
        }
    ]
    bg_db = [
        {
            "name": "treatment of sulfidic tailings, generic, backfilling",
            "reference product": "sulfidic tailings, generic",
            "location": "GLO",
        }
    ]

    filtered = _remove_activities_existing_in_background(additional_activities, bg_db)

    assert len(filtered) == 1
    assert filtered[0]["location"] == "RER"
