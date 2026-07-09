"""Convert IAM variable assumptions into parameter dictionaries."""

from pathlib import Path
from typing import Any

from simplm_parametrization.utils.load_utils import load_yaml


CONFIG_DIR = Path(__file__).parent.parent / "config"
IAM_MAPPING_FILE = CONFIG_DIR / "iam_variable_mapping.yml"


def _coord_values(iam_data: Any, coord_name: str) -> list[str]:
    """Return coordinate values as normalized strings."""
    raw_values = iam_data.coords[coord_name]
    values = getattr(raw_values, "values", raw_values)

    normalized: list[str] = []
    for value in values:
        if hasattr(value, "item"):
            value = value.item()
        normalized.append(str(value))
    return normalized


def extract_parameter_iam(
    iam_data: Any,
) -> dict[str, dict[str, list[dict[str, Any]]]]:
    """Convert IAM variables to pipeline-compatible parameter assumptions.
    # TODO this works so far only for parameters directly taken from IAM variables
      still needs to be implemented for ore grade and SSP related parameters

    Args:
                iam_data (Any): IAM payload dictionary with keys:
                        - "iam_variables": xarray-like data with dimensions/coordinates
                            "variables" and "region".
                        - "iam_to_ecoinvent_regions": mapping from IAM region name to a list
                            of ecoinvent locations.

    Returns:
        dict[str, dict[str, list[dict[str, Any]]]]: Parameter assumptions in the same
            nested format as extract_parameter_excel, with IAM-specific support for
            multiple regional entries per parameter.
    """
    iam_variables_data = iam_data["iam_data"]
    iam_to_ecoinvent_regions = iam_data["region_mapping"]

    iam_variables = _coord_values(iam_variables_data, "variables")
    regions = _coord_values(iam_variables_data, "region")

    mapping_data = load_yaml(str(IAM_MAPPING_FILE)) or {}
    iam_mapping = mapping_data.get("iam_to_parameters", {})

    scenario_parameters: dict[str, list[dict[str, Any]]] = {}

    for iam_variable, specification in iam_mapping.items():
        parameters = specification.get("parameters", []) if isinstance(specification, dict) else []
        if not parameters:
            continue

        default_value = specification.get("default")
        for region in regions:
            iam_value = max(0.0, min(1.0, float(iam_variables_data.sel(variables=iam_variable, region=region).item())))
            location = iam_to_ecoinvent_regions.get(region, [region])
            if str(region).strip().lower() == "world":
                location = ["GLO", "RoW"]

            for parameter_name in parameters:
                parameter_entries = scenario_parameters.setdefault(parameter_name, [])
                parameter_entries.append({
                    "value": iam_value,
                    "default": default_value,
                    "location": location,
                })

    print(
        "\n"
        "Extracting IAM parameter assumptions...\n"
        "-------------------------------------"
    )
    non_zero_count = sum(
        1
        for entries in scenario_parameters.values()
        for entry in entries
        if entry.get("value") not in (None, 0)
    )
    print(
        f'For IAM scenario "iam", {non_zero_count} parameters have been extracted.'
    )

    return {"iam": scenario_parameters}
