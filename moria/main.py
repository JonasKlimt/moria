"""Public entry point that runs the extract, transform and load pipeline on an LCI database.

Inputs are a Brightway database name or a wurst activity list plus an Excel parameter file or
IAM data. Outputs are parametrized Brightway databases (plus a scenario difference CSV in
superstructure mode) or parametrized wurst lists.
"""

import copy
import time
from typing import Any

from moria.extract.extract_additional_lcis import (
    DEFAULT_MULTIFUNCTIONALITY,
    extract_additional_lcis,
    validate_multifunctionality,
)
from moria.extract.extract_db import extract_activity_db
from moria.extract.extract_parameters import extract_parameter_excel
from moria.load.export_db import export_activities
from moria.load.export_scenario_difference import (
    _default_sdf_path,
    build_scenario_difference,
    export_scenario_difference_file,
)
from moria.transform.parametrization import apply_parameters, collect_created_activities
from moria.utils.profiling_utils import profile_enabled, timed

ACTIVITIES = list[dict[str, Any]]


def _is_wurst_list(db: Any) -> bool:
    """Return True when db looks like a wurst database list."""
    return isinstance(db, list) and all(isinstance(activity, dict) for activity in db)


def _resolve_mode(
    fg_db: str | ACTIVITIES,
    excel_filepath: str | None,
    iam_data: Any | None,
    bg_db: str | None,
    superstructure: bool = False,
) -> str:
    """Resolve a valid invocation mode for parametrize_inventories.

    Mode 4 is mode 1 that emits one superstructure base plus a scenario difference file, so
    it needs the same Brightway inputs as mode 1.

    Args:
        fg_db: Brightway database name or wurst list.
        excel_filepath: Path to the Excel parameter file, if given.
        iam_data: IAM input data, if given.
        bg_db: Background Brightway database name, if given.
        superstructure: Whether superstructure mode was requested.

    Returns:
        The mode name.

    Raises:
        ValueError: If the argument combination matches no supported mode.
    """
    has_excel = excel_filepath is not None
    has_iam = iam_data is not None
    is_brightway_excel = isinstance(fg_db, str) and has_excel and bg_db is not None and not has_iam

    if superstructure:
        if is_brightway_excel:
            return "mode_4_brightway_superstructure"
        raise ValueError(
            "Superstructure mode requires a Brightway foreground name (str) + excel_filepath + "
            "bg_db, and no iam_data."
        )

    if is_brightway_excel:
        return "mode_1_brightway_excel"

    if _is_wurst_list(fg_db) and has_excel and not has_iam:
        return "mode_2_wurst_excel"

    if _is_wurst_list(fg_db) and has_iam and not has_excel:
        return "mode_3_wurst_iam"

    raise ValueError(
        "Invalid argument combination. Supported combinations are: "
        "(1) fg_db as brightway database name + excel_filepath + bg_db, "
        "(2) fg_db as wurst list + excel_filepath, "
        "(3) fg_db as wurst list + iam_data."
    )


def _extract_parameters(
    mode: str,
    excel_filepath: str | None,
    iam_data: Any | None,
    scenario_name: str,
) -> tuple[dict[str, Any], str]:
    """Extract parameter assumptions and resolve the scenario to run.

    Args:
        mode: Invocation mode returned by `_resolve_mode`.
        excel_filepath: Path to the Excel parameter file (Excel modes).
        iam_data: IAM input data (mode 3).
        scenario_name: Requested scenario, or "all".

    Returns:
        The parameters per scenario and the effective scenario name.

    Raises:
        ValueError: If mode 2 has no single resolvable scenario.
    """
    if mode == "mode_3_wurst_iam":
        # Imported here because the IAM extractor is not part of the released package yet
        from moria.extract.extract_iam_parameters import extract_parameter_iam

        parameters = extract_parameter_iam(iam_data)
        return parameters, next(iter(parameters))

    parameters = extract_parameter_excel(excel_filepath, scenario_name=scenario_name)

    # Mode 2 (wurst + Excel) needs exactly one scenario: pick the only one or raise.
    if mode == "mode_2_wurst_excel" and scenario_name == "all":
        available = list(parameters)
        if len(available) != 1:
            raise ValueError(
                "Mode 2 (Wurst + Excel) requires a single scenario but no scenario_name "
                "was specified and the parameter file contains multiple scenarios: "
                f"{available}. Pass scenario_name=<name> to select one."
            )
        return parameters, available[0]

    return parameters, scenario_name


def _parametrize_scenario(
    activities: ACTIVITIES,
    scenario_parameters: dict[str, Any],
    fg_db: str | ACTIVITIES,
    bg_db: str | ACTIVITIES,
    original_format: str,
    scenario: str,
    profile: bool,
    multifunctionality: str,
    label: str = "",
) -> ACTIVITIES:
    """Add additional LCIs, apply the parameters and export one scenario.

    Args:
        activities: Foreground activities to modify in place.
        scenario_parameters: Parameter assumptions of this scenario.
        fg_db: Foreground Brightway database name or wurst list.
        bg_db: Background Brightway database name or wurst list.
        original_format: "brightway" or "wurst".
        scenario: Scenario name, used for the exported database name.
        profile: Whether to print timings.
        multifunctionality: How multifunctionality is resolved for additional LCIs.
        label: Prefix for timing lines.

    Returns:
        The parametrized activities.
    """
    with timed(f"{label}extract_additional_lcis", profile):
        additional_activities = extract_additional_lcis(
            bg_db=bg_db,
            parameters_dict=scenario_parameters,
            multifunctionality=multifunctionality,
            fg_activities=activities,
        )

    with timed(f"{label}merge additional activities", profile):
        activities.extend(additional_activities)

    with timed(f"{label}apply_parameters total", profile):
        parametrized = apply_parameters(activities, scenario_parameters, bg_db)

    # Brightway output gets one database per scenario.
    export_name = f"{fg_db}_{scenario}" if original_format == "brightway" else None
    export_activities(parametrized, bg_db, original_format, db_name=export_name)
    return parametrized


def _run_superstructure(
    activities: ACTIVITIES,
    fg_db: str,
    bg_db: str,
    parameters: dict[str, Any],
    original_format: str,
    path_to_scenario_difference_file: str | None,
    multifunctionality: str,
) -> dict[str, Any]:
    """Write the superstructure base database and its scenario difference file (mode 4).

    The base holds the foreground plus all additional inventories. It is re-extracted after
    export so keys match what Brightway registered.

    Args:
        activities: Foreground activities extracted from fg_db.
        fg_db: Foreground Brightway database name.
        bg_db: Background Brightway database name.
        parameters: Parameter assumptions per scenario.
        original_format: Format of the foreground database.
        path_to_scenario_difference_file: Destination '.csv' path, or None for the default.
        multifunctionality: How multifunctionality is resolved for additional LCIs.

    Returns:
        Dict with 'superstructure_db', 'scenario_difference_file' and 'sdf'.
    """
    # The user foreground must not already contain the additional activities.
    activities.extend(
        extract_additional_lcis(
            bg_db=bg_db,
            parameters_dict=None,
            multifunctionality=multifunctionality,
            fg_activities=activities,
        )
    )
    # Activities that handlers create (e.g. biobased heat) must exist in the base too.
    activities.extend(collect_created_activities(activities, parameters, bg_db))

    superstructure_db = f"{fg_db}_superstructure"
    export_activities(activities, bg_db, original_format, db_name=superstructure_db)
    base_activities, _ = extract_activity_db(superstructure_db)

    # Every exchange that differs between scenarios, relative to the single base database.
    scenario_difference = build_scenario_difference(base_activities, parameters, bg_db)
    path = path_to_scenario_difference_file or _default_sdf_path(fg_db)
    written_path = export_scenario_difference_file(scenario_difference, path)
    print(
        "\nSuperstructure export complete.\n"
        "-------------------------------\n"
        f"Base database:            '{superstructure_db}'\n"
        f"Scenario difference file: '{written_path}'"
    )
    return {
        "superstructure_db": superstructure_db,
        "scenario_difference_file": written_path,
        "sdf": scenario_difference,
    }


def parametrize_inventories(
    fg_db: str | ACTIVITIES,
    excel_filepath: str | None = None,
    scenario_name: str | None = "all",
    iam_data: Any | None = None,
    bg_db: str | None = None,
    superstructure: bool = False,
    path_to_scenario_difference_file: str | None = None,
    multifunctionality: str = DEFAULT_MULTIFUNCTIONALITY,
) -> ACTIVITIES | dict[str, ACTIVITIES] | dict[str, Any]:
    """Run the parametrization pipeline for the supported invocation modes.

    Args:
        fg_db: Brightway database name string, or wurst list of activity dictionaries.
        excel_filepath: Path to the Excel parameter file. Required for Excel-based runs
            (Modes 1 and 2).
        scenario_name: Scenario name from the parameter file. When "all" (default), all
            scenarios are applied.
        iam_data: IAM input data for Mode 3. Expected to provide a variables-region
            structure used to derive parameter assumptions.
        bg_db: Background brightway database name. Required for Mode 1. Not needed for
            Mode 2: the fg_db list itself is used as the background.
        superstructure: When True, run superstructure mode (Mode 4; requires the Mode 1
            Brightway inputs): write a single base database ('{fg_db}_superstructure') and
            one scenario difference file describing every exchange that differs between
            scenarios, instead of one database per scenario. Always spans all scenarios.
        path_to_scenario_difference_file: Destination '.csv' path for the scenario
            difference file (superstructure mode only). Defaults to
            '{fg_db}_scenario_difference_file.csv' in the caller's working directory.
        multifunctionality: How multifunctionality is resolved, "economic allocation"
            (default) or "substitution". Selects the matching dataset among additional
            LCIs tagged with the option in their name (so far only the bioleaching dataset).
            With "substitution", the bioleaching co-products are credited with foreground
            datasets if fg_db holds all of them, otherwise with ecoinvent datasets.

    Returns:
        Single scenario: list of parametrized activities. "all" scenarios: mapping from
        scenario to parametrized activities. Superstructure mode: dict with
        'superstructure_db', 'scenario_difference_file' and 'sdf' (the scenario difference
        DataFrame).

    Raises:
        ValueError: If arguments do not match one of the supported modes, or the requested
            scenario does not exist, or multifunctionality is not supported.
    """
    validate_multifunctionality(multifunctionality)
    # (1) brightway + Excel, (2) wurst + Excel, (3) wurst + IAM, (4) brightway superstructure
    mode = _resolve_mode(fg_db, excel_filepath, iam_data, bg_db, superstructure)
    print(f"Multifunctionality resolved via: {multifunctionality}")

    profile = profile_enabled()
    pipeline_started = time.perf_counter()

    # Extract activities from bw to ws format if needed
    activities, original_format = extract_activity_db(fg_db)

    # Without a background database, background and foreground are assumed to be one database
    effective_bg_db = bg_db if bg_db is not None else fg_db
    effective_scenario_name = scenario_name or "all"

    if mode == "mode_4_brightway_superstructure":
        # Superstructure always spans every scenario; a single scenario is not meaningful.
        if effective_scenario_name != "all":
            print(
                "Superstructure mode runs on all defined scenarios; selecting a single scenario "
                f"('{effective_scenario_name}') is not valid. Running all scenarios."
            )
        parameters = extract_parameter_excel(excel_filepath, scenario_name="all")
        return _run_superstructure(
            activities,
            fg_db,
            effective_bg_db,
            parameters,
            original_format,
            path_to_scenario_difference_file,
            multifunctionality,
        )

    parameters, effective_scenario_name = _extract_parameters(
        mode, excel_filepath, iam_data, effective_scenario_name
    )

    if effective_scenario_name != "all":
        if effective_scenario_name not in parameters:
            raise ValueError(
                f"Scenario '{effective_scenario_name}' not found in parameter file. "
                f"Available scenarios: {list(parameters)}"
            )

        # Copy wurst input so the caller's database stays untouched (mode 3 works in place).
        if original_format == "wurst" and mode != "mode_3_wurst_iam":
            with timed("wurst deepcopy", profile):
                activities = copy.deepcopy(activities)

        result = _parametrize_scenario(
            activities,
            parameters[effective_scenario_name],
            fg_db,
            effective_bg_db,
            original_format,
            effective_scenario_name,
            profile,
            multifunctionality,
        )
        if profile:
            print(
                "Pipeline timing: parametrize_inventories total: "
                f"{time.perf_counter() - pipeline_started:.3f}s"
            )
        return result

    # Multiple scenarios (modes 1 and 2 only; IAM input has a single scenario)
    all_parametrized: dict[str, ACTIVITIES] = {}
    for scenario, scenario_parameters in parameters.items():
        label = f"[{scenario}] "
        if original_format == "brightway":
            fresh_activities, _ = extract_activity_db(fg_db)
        else:
            with timed(f"{label}wurst deepcopy", profile):
                fresh_activities = copy.deepcopy(activities)

        all_parametrized[scenario] = _parametrize_scenario(
            fresh_activities,
            scenario_parameters,
            fg_db,
            effective_bg_db,
            original_format,
            scenario,
            profile,
            multifunctionality,
            label,
        )

    if profile:
        print(
            "Pipeline timing: parametrize_inventories total: "
            f"{time.perf_counter() - pipeline_started:.3f}s"
        )
    return all_parametrized
