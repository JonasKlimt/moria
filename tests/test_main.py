import copy

import pytest

from simplm_parametrization import main


def test_parametrize_inventories_mode_1_brightway_excel(monkeypatch):
    calls = {"export": []}

    def fake_extract_activity_db(db):
        assert db == "fg"
        return [{"name": "activity", "database": "fg", "exchanges": []}], "brightway"

    def fake_extract_parameter_excel(path, scenario_name="all"):
        assert path == "params.xlsx"
        assert scenario_name == "scenario_a"
        return {"scenario_a": {"p1": {"value": 1, "default": 0}}}

    def fake_extract_additional_lcis(bg_db=None, parameters_dict=None):
        assert bg_db == "bg"
        assert parameters_dict == {"p1": {"value": 1, "default": 0}}
        return []

    def fake_apply_parameters(activities, parameter_values, bg_db):
        assert bg_db == "bg"
        return activities

    def fake_export(activities, bg_db, original_format, db_name=None):
        calls["export"].append((bg_db, original_format, db_name))

    monkeypatch.setattr(main, "extract_activity_db", fake_extract_activity_db)
    monkeypatch.setattr(main, "extract_parameter_excel", fake_extract_parameter_excel)
    monkeypatch.setattr(main, "extract_additional_lcis", fake_extract_additional_lcis)
    monkeypatch.setattr(main, "apply_parameters", fake_apply_parameters)
    monkeypatch.setattr(main, "export", fake_export)

    result = main.parametrize_inventories(
        fg_db="fg",
        excel_filepath="params.xlsx",
        scenario_name="scenario_a",
        bg_db="bg",
    )

    assert isinstance(result, list)
    assert calls["export"] == [("bg", "brightway", "fg_scenario_a")]


def test_parametrize_inventories_mode_2_wurst_excel_uses_fg_db_as_bg_db(monkeypatch):
    """When no bg_db is supplied in Mode 2, the fg_db list itself is used as bg_db."""
    fg_db = [{"name": "activity", "database": "fg", "exchanges": []}]
    captured_bg = {}

    def fake_extract_activity_db(db):
        assert db is fg_db
        return db, "wurst"

    def fake_extract_parameter_excel(path, scenario_name="all"):
        return {"scenario_a": {"p1": {"value": 1, "default": 0}}}

    def fake_extract_additional_lcis(bg_db=None, parameters_dict=None):
        captured_bg["additional"] = bg_db
        return []

    def fake_apply_parameters(activities, parameter_values, bg_db):
        captured_bg["apply"] = bg_db
        return activities

    def fake_export(activities, bg_db, original_format, db_name=None):
        captured_bg["export"] = bg_db
        assert original_format == "wurst"
        assert db_name is None

    monkeypatch.setattr(main, "extract_activity_db", fake_extract_activity_db)
    monkeypatch.setattr(main, "extract_parameter_excel", fake_extract_parameter_excel)
    monkeypatch.setattr(main, "extract_additional_lcis", fake_extract_additional_lcis)
    monkeypatch.setattr(main, "apply_parameters", fake_apply_parameters)
    monkeypatch.setattr(main, "export", fake_export)

    result = main.parametrize_inventories(
        fg_db=fg_db,
        excel_filepath="params.xlsx",
        scenario_name="scenario_a",
    )

    assert isinstance(result, list)
    # All downstream calls should have received the fg_db list itself as bg_db
    assert captured_bg["additional"] is fg_db
    assert captured_bg["apply"] is fg_db
    assert captured_bg["export"] is fg_db


def test_parametrize_inventories_mode_3_wurst_iam_uses_iam_parameters(monkeypatch):
    fg_db = [{"name": "a", "database": "fg", "location": "EUR", "exchanges": []}]
    captured = {}

    def fake_extract_activity_db(db):
        assert db is fg_db
        return db, "wurst"

    def fake_extract_parameter_iam(iam_data):
        assert iam_data == {"foo": 1}
        return {
            "iam": {
                "energy efficiency": [
                    {
                        "value": 0.5,
                        "default": None,
                        "location": "EUR",
                    }
                ]
            }
        }

    def fake_extract_additional_lcis(bg_db=None, parameters_dict=None):
        captured["additional_bg"] = bg_db
        captured["parameters_dict"] = parameters_dict
        return []

    def fake_apply_parameters(activities, parameter_values, bg_db):
        captured["apply_bg"] = bg_db
        captured["apply_values"] = parameter_values
        return activities

    def fake_export(activities, bg_db, original_format, db_name=None):
        captured["export_bg"] = bg_db
        captured["original_format"] = original_format
        captured["db_name"] = db_name

    monkeypatch.setattr(main, "extract_activity_db", fake_extract_activity_db)
    monkeypatch.setattr(main, "extract_parameter_iam", fake_extract_parameter_iam)
    monkeypatch.setattr(main, "extract_additional_lcis", fake_extract_additional_lcis)
    monkeypatch.setattr(main, "apply_parameters", fake_apply_parameters)
    monkeypatch.setattr(main, "export", fake_export)

    result = main.parametrize_inventories(fg_db=fg_db, iam_data={"foo": 1})

    assert isinstance(result, list)
    assert captured["additional_bg"] is fg_db
    assert captured["apply_bg"] is fg_db
    assert captured["export_bg"] is fg_db
    assert captured["original_format"] == "wurst"
    assert captured["db_name"] is None


def test_parametrize_inventories_raises_on_invalid_combination():
    with pytest.raises(ValueError, match="Supported combinations"):
        main.parametrize_inventories(fg_db="fg")


def test_parametrize_inventories_mode_2_accepts_explicit_bg_db(monkeypatch):
    fg_db = [{"name": "activity", "database": "fg", "exchanges": []}]
    captured = {"bg": None}

    monkeypatch.setattr(main, "extract_activity_db", lambda db: (db, "wurst"))
    monkeypatch.setattr(
        main,
        "extract_parameter_excel",
        lambda path, scenario_name="all": {"scenario_a": {"p1": {"value": 1, "default": 0}}},
    )
    monkeypatch.setattr(main, "extract_additional_lcis", lambda bg_db=None, parameters_dict=None: [])

    def fake_apply_parameters(activities, parameter_values, bg_db):
        captured["bg"] = bg_db
        return activities

    monkeypatch.setattr(main, "apply_parameters", fake_apply_parameters)
    monkeypatch.setattr(main, "export", lambda activities, bg_db, original_format, db_name=None: None)

    main.parametrize_inventories(
        fg_db=fg_db,
        excel_filepath="params.xlsx",
        scenario_name="scenario_a",
        bg_db="bg-explicit",
    )

    assert captured["bg"] == "bg-explicit"


def test_parametrize_inventories_mode_2_no_scenario_single_available_uses_it(monkeypatch):
    """When no scenario_name is given in Mode 2 and the file has one scenario, use it silently."""
    fg_db = [{"name": "activity", "database": "fg", "exchanges": []}]
    captured = {"scenario": None}

    monkeypatch.setattr(main, "extract_activity_db", lambda db: (db, "wurst"))
    monkeypatch.setattr(
        main,
        "extract_parameter_excel",
        lambda path, scenario_name="all": {"only_scenario": {"p1": {"value": 1, "default": 0}}},
    )
    monkeypatch.setattr(main, "extract_additional_lcis", lambda bg_db=None, parameters_dict=None: [])

    def fake_apply_parameters(activities, parameter_values, bg_db):
        captured["scenario"] = parameter_values
        return activities

    monkeypatch.setattr(main, "apply_parameters", fake_apply_parameters)
    monkeypatch.setattr(main, "export", lambda activities, bg_db, original_format, db_name=None: None)

    result = main.parametrize_inventories(fg_db=fg_db, excel_filepath="params.xlsx")

    assert isinstance(result, list)
    assert captured["scenario"] == {"p1": {"value": 1, "default": 0}}


def test_parametrize_inventories_mode_2_no_scenario_multiple_available_raises(monkeypatch):
    """When no scenario_name is given in Mode 2 and the file has multiple scenarios, raise ValueError."""
    fg_db = [{"name": "activity", "database": "fg", "exchanges": []}]

    monkeypatch.setattr(main, "extract_activity_db", lambda db: (db, "wurst"))
    monkeypatch.setattr(
        main,
        "extract_parameter_excel",
        lambda path, scenario_name="all": {
            "scenario_a": {"p1": {"value": 1, "default": 0}},
            "scenario_b": {"p1": {"value": 0.5, "default": 0}},
        },
    )

    with pytest.raises(ValueError, match="multiple scenarios"):
        main.parametrize_inventories(fg_db=fg_db, excel_filepath="params.xlsx")
