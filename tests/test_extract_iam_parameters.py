import numpy as np
import pytest

xr = pytest.importorskip("xarray")

from simplm_parametrization.extract.extract_iam_parameters import extract_parameter_iam


def make_dummy_combined(seed: int = 42) -> "xr.DataArray":
    """Standalone dummy IAM DataArray with dimensions (variables, region)."""
    rng = np.random.default_rng(seed)

    variables = [
        "Steel BF/BOF efficiency",
        "Wind and PV renewable shares in electricity mix",
        "Electric truck share (highest weight class)",
        "Electricity share other industry",
        "Hydrogen share other industry",
        "Solid biomass share other industry",
    ]

    regions = [
        "EUR",
        "USA",
        "CHN",
        "IND",
        "LAM",
        "MEA",
        "REF",
        "OAS",
    ]

    data = rng.uniform(0.0, 1.0, size=(len(variables), len(regions)))

    dummy = xr.DataArray(
        data=data,
        dims=("variables", "region"),
        coords={"variables": variables, "region": regions},
        name="dummy_combined",
    )
    return dummy


def make_dummy_iam_payload(seed: int = 42) -> dict:
    iam_variables = make_dummy_combined(seed=seed)
    iam_to_ecoinvent_regions = {
        "EUR": ["RER", "DE"],
        "USA": ["US"],
        "CHN": ["CN"],
        "IND": ["IN"],
        "LAM": ["RLA"],
        "MEA": ["RME"],
        "REF": ["RU"],
        "OAS": ["UN-SEASIA"],
    }
    return {
        "iam_data": iam_variables,
        "region_mapping": iam_to_ecoinvent_regions,
    }


def test_extract_parameter_iam_returns_excel_compatible_structure():
    dummy_payload = make_dummy_iam_payload()

    result = extract_parameter_iam(dummy_payload)

    assert isinstance(result, dict)
    assert "iam" in result

    scenario_params = result["iam"]
    assert isinstance(scenario_params, dict)

    # 8 mapped parameters, each with 8 region-specific entries.
    assert len(scenario_params) == 8

    first_key = "energy efficiency"
    assert first_key in scenario_params

    entries = scenario_params[first_key]
    assert isinstance(entries, list)
    assert len(entries) == 8

    entry = entries[0]
    assert set(entry.keys()) == {"value", "default", "location"}
    assert isinstance(entry["value"], float)
    assert 0 <= entry["value"] <= 1
    assert isinstance(entry["location"], list)
    assert len(entry["location"]) > 0


def test_extract_parameter_iam_expands_one_to_many_mapping_per_region():
    dummy_payload = make_dummy_iam_payload()

    result = extract_parameter_iam(dummy_payload)
    scenario_params = result["iam"]
    dummy = dummy_payload["iam_data"]

    expected = float(
        dummy.sel(variables="Steel BF/BOF efficiency", region="USA").item()
    )
    energy_by_location = {
        tuple(entry["location"]): entry["value"]
        for entry in scenario_params["energy efficiency"]
    }
    material_by_location = {
        tuple(entry["location"]): entry["value"]
        for entry in scenario_params["material efficiency"]
    }
    usa_key = tuple(dummy_payload["region_mapping"]["USA"])
    assert energy_by_location[usa_key] == expected
    assert material_by_location[usa_key] == expected


def test_extract_parameter_iam_world_region_forces_glo_row_mapping():
    iam_variables = make_dummy_combined(seed=123)
    iam_variables = iam_variables.reindex(region=list(iam_variables.coords["region"].values) + ["World"])
    iam_variables.loc[{"region": "World"}] = iam_variables.loc[{"region": "EUR"}]

    payload = {
        "iam_data": iam_variables,
        "region_mapping": {
            "EUR": ["RER", "DE"],
            "USA": ["US"],
            "CHN": ["CN"],
            "IND": ["IN"],
            "LAM": ["RLA"],
            "MEA": ["RME"],
            "REF": ["RU"],
            "OAS": ["UN-SEASIA"],
            "World": ["CN", "RER", "GLO", "RoW"],
        },
    }

    result = extract_parameter_iam(payload)
    locations = [entry["location"] for entry in result["iam"]["energy efficiency"]]

    assert ["GLO", "RoW"] in locations

