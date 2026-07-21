"""Package entry point for the parametrization pipeline."""

import copy
import os
import time
from typing import Any

from simplm_parametrization.extract.extract_db import extract_activity_db
from simplm_parametrization.extract.extract_parameters import extract_parameter_excel
from simplm_parametrization.extract.extract_additional_lcis import extract_additional_lcis
from simplm_parametrization.extract.extract_iam_parameters import extract_parameter_iam
from simplm_parametrization.transform.parametrization import _load_stage_aliases, _matches_stage, apply_parameters
from simplm_parametrization.load.export_db import export
from simplm_parametrization.load.export_scenario_difference import (
	build_scenario_difference,
	export_scenario_difference_file,
	_default_sdf_path,
)


def _profile_enabled() -> bool:
	"""Return True when pipeline profiling output is enabled."""
	return os.getenv("LCI_MODEL_PROFILE", "0") == "1"


def _print_profile_timing(label: str, seconds: float) -> None:
	"""Print one pipeline timing line in a consistent format."""
	print(f"Pipeline timing: {label}: {seconds:.3f}s")


def _is_wurst_list(db: Any) -> bool:
	"""Return True when db looks like a wurst database list."""
	return isinstance(db, list) and all(isinstance(activity, dict) for activity in db)


def _resolve_mode(
	fg_db: str | list[dict[str, Any]],
	excel_filepath: str | None,
	iam_data: Any | None,
	bg_db: str | None,
	superstructure: bool = False,
) -> str:
	"""Resolve a valid invocation mode for parametrize_inventories."""
	has_excel = excel_filepath is not None
	has_iam = iam_data is not None

	# Mode 4 is Mode 1 that emits one superstructure base + scenario difference file instead of
	# one Brightway database per scenario. It therefore needs the same Brightway inputs as Mode 1.
	if superstructure:
		if isinstance(fg_db, str) and has_excel and bg_db is not None and not has_iam:
			return "mode_4_brightway_superstructure"
		raise ValueError(
			"Superstructure mode requires a Brightway foreground name (str) + excel_filepath + "
			"bg_db, and no iam_data."
		)

	if isinstance(fg_db, str) and has_excel and bg_db is not None and not has_iam:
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


def _prefilter_parametrizable_activities(
	activities: list[dict[str, Any]],
) -> list[dict[str, Any]]:
	"""Keep only activities that can match stage selectors to reduce loop cost."""
	stage_aliases = _load_stage_aliases()
	return [
		activity
		for activity in activities
		if _matches_stage(str(activity.get("name", "")), "all", stage_aliases)
	]


def parametrize_inventories(
	fg_db: str | list[dict[str, Any]],
	excel_filepath: str | None = None,
	scenario_name: str | None = "all",
	iam_data: Any | None = None,
	bg_db: str | None = None,
	superstructure: bool = False,
	path_to_scenario_difference_file: str | None = None,
) -> 'list[dict[str, Any]] | dict[str, list[dict[str, Any]]] | dict[str, Any]':
	"""
	Run the parametrization pipeline for the supported invocation modes.

	Args:
		fg_db (str | list[dict[str, Any]]):
			- Brightway database name string, or
			- Wurst list of activity dictionaries.
		excel_filepath (str | None): Path to the Excel parameter file. Required for
			Excel-based runs (Modes 1 and 2).
		scenario_name (str | None): Scenario name from the parameter file. When "all"
			(default), all scenarios are applied.
		iam_data (Any | None): IAM input data for Mode 3. Expected to provide
			a variables-region structure used to derive parameter assumptions.
		bg_db (str | None): Background brightway database name. Required for Mode 1.
			Not needed for Mode 2: the fg_db list itself is used as the background.
		superstructure (bool): When True, run superstructure mode (Mode 4; requires the Mode 1
			Brightway inputs): write a single base database ('{fg_db}_superstructure') and one
			scenario difference file describing every exchange that differs between scenarios,
			instead of one database per scenario. Always spans all scenarios.
		path_to_scenario_difference_file (str | None): Destination '.csv' path for the
			scenario difference file (superstructure mode only). Defaults to
			'{fg_db}_scenario_difference_file.csv' in the caller's working directory.

	Returns:
		list[dict[str, Any]] | dict[str, list[dict[str, Any]]] | dict[str, Any]:
			- Single scenario: list of parametrized activities.
			- "all" scenarios: mapping from scenario to parametrized activities.
			- Superstructure mode: dict with 'superstructure_db', 'scenario_difference_file'
			  and 'sdf' (the scenario difference DataFrame).

	Raises:
		ValueError: If arguments do not match one of the supported modes.
	"""
	# Check which mode the user is trying to run based on the provided arguments:
	# (1) brightway project with user-provided Excel file
	# (2) wurst project with user-provided Excel file
	# (3) wurst project with IAM variables
	# (4) brightway superstructure: one base database + one scenario difference file
	mode = _resolve_mode(fg_db, excel_filepath, iam_data, bg_db, superstructure)

	# Enable profiling
	profile = _profile_enabled()
	pipeline_started = time.perf_counter() if profile else 0.0

	# Extract activities from bw to ws format if needed
	activities, original_format = extract_activity_db(fg_db)

	# If no background database was provided,
	# background and foreground activities are assumed to be in one database
	effective_bg_db = bg_db if bg_db is not None else fg_db

	# If not otherwiese specified all given scenario will be processed
	effective_scenario_name = scenario_name or "all"

	####### Workflow for superstructure mode (Mode 4) #######
	if mode == "mode_4_brightway_superstructure":
		# Superstructure always spans every scenario; a single scenario is not meaningful.
		if effective_scenario_name != "all":
			print(
				"Superstructure mode runs on all defined scenarios; selecting a single scenario "
				f"('{effective_scenario_name}') is not valid. Running all scenarios."
			)
			effective_scenario_name = "all"

		parameters = extract_parameter_excel(excel_filepath, scenario_name=effective_scenario_name)

		# Build the base once: fresh foreground + ALL additional inventories (every sheet). The
		# user foreground must not already contain these additional activities. This same extended
		# base is the Brightway database the scenario difference file is later applied on top of.
		additional_activities = extract_additional_lcis(bg_db=effective_bg_db, parameters_dict=None)
		activities.extend(additional_activities)

		# Export the base ("superstructure") database, then re-extract so codes/keys match exactly
		# what Brightway registered (the difference file and fast-LCA lookups resolve against these).
		superstructure_db = f"{fg_db}_superstructure"
		export(activities, effective_bg_db, original_format, db_name=superstructure_db)
		base_activities, _ = extract_activity_db(superstructure_db)

		# Build and write the scenario difference file: every exchange that differs between
		# scenarios, expressed relative to the single base database.
		df = build_scenario_difference(base_activities, parameters, effective_bg_db)
		path = path_to_scenario_difference_file or _default_sdf_path(fg_db)
		written_path = export_scenario_difference_file(df, path)
		print(
			"\nSuperstructure export complete.\n"
			"-------------------------------\n"
			f"Base database:            '{superstructure_db}'\n"
			f"Scenario difference file: '{written_path}'"
		)
		return {
			"superstructure_db": superstructure_db,
			"scenario_difference_file": written_path,
			"sdf": df,
		}

	# Determine how inputs should be processed based on the invocation mode
	if mode == "mode_3_wurst_iam":
		if iam_data is None:
			raise ValueError("iam_data is required for Mode 3 (Wurst + IAM).")
		# Find parameter assumptions based on IAM variables
		parameters = extract_parameter_iam(iam_data)
		# Find single scenario name
		effective_scenario_name = next(iter(parameters.keys()))
	else: # At this point mode is either mode_1_brightway_excel or mode_2_wurst_excel.
		if excel_filepath is None:
			raise ValueError("excel_filepath is required for Excel-based modes.")
		# Extract parameters from Excel file for the specified scenario(s)
		parameters = extract_parameter_excel(excel_filepath, scenario_name=effective_scenario_name)

		# Mode 2 (Wurst+Excel) requires exactly one scenario to be resolved.
		# If the user did not specify one (effective_scenario_name is still "all"),
		# silently pick the single available scenario or raise a descriptive error.
		if mode == "mode_2_wurst_excel" and effective_scenario_name == "all":
			available = list(parameters.keys())
			if len(available) == 1:
				effective_scenario_name = available[0]
			else:
				raise ValueError(
					"Mode 2 (Wurst + Excel) requires a single scenario but no scenario_name "
					"was specified and the parameter file contains multiple scenarios: "
					f"{available}. Pass scenario_name=<name> to select one."
				)


	####### Workflow for a single scenario #######
	# If a single scenario is selected, check if it exists in the user-provided Excel
	if effective_scenario_name != "all":
		if effective_scenario_name not in parameters:
			raise ValueError(
				f"Scenario '{effective_scenario_name}' not found in parameter file. "
				f"Available scenarios: {list(parameters.keys())}"
			)

	    # Deepcopy the wurst database for mode 2 to avoid modifying the original database
		activities_to_modify = activities
		if original_format == "wurst":
			if mode != "mode_3_wurst_iam":
				wurst_prepare_started = time.perf_counter() if profile else 0.0
				activities_to_modify = copy.deepcopy(activities)
				if profile:
					_print_profile_timing("wurst deepcopy", time.perf_counter() - wurst_prepare_started)
		
		# Extract all additional LCIs needed for the parametrization
		additional_started = time.perf_counter() if profile else 0.0
		additional_activities = extract_additional_lcis(
			bg_db=effective_bg_db,
			parameters_dict=parameters[effective_scenario_name],
		)
		if profile:
			_print_profile_timing("extract_additional_lcis", time.perf_counter() - additional_started)

		# Merge the additional LCIs with the (foreground) database
		extend_started = time.perf_counter() if profile else 0.0
		activities_to_modify.extend(additional_activities)
		if profile:
			_print_profile_timing("merge additional activities", time.perf_counter() - extend_started)

		# Apply the parameter assumptions to the relevant activities in the database
		apply_started = time.perf_counter() if profile else 0.0
		parametrized_activities = apply_parameters(
			activities_to_modify,
			parameters[effective_scenario_name],
			effective_bg_db,
		)
		if profile:
			_print_profile_timing("apply_parameters total", time.perf_counter() - apply_started)

		# For brightway mode create a new database name
		export_name = None
		if original_format == "brightway" and isinstance(fg_db, str):
			export_name = f"{fg_db}_{effective_scenario_name}"
		# Export the modified activities back to the original format (brightway)
		export(parametrized_activities, effective_bg_db, original_format, db_name=export_name)
		if profile:
			_print_profile_timing("parametrize_inventories total", time.perf_counter() - pipeline_started)

		return parametrized_activities

	####### Workflow for multiple scenarios #######
	all_parametrized: dict[str, list[dict[str, Any]]] = {}
	# This only applies to mode 1 and 2 as IAM variables only apply to one scenario
	for scenario in parameters.keys():
		# Extract brightway database or deepcopy wurst database
		if original_format == "brightway":
			activities_fresh, _ = extract_activity_db(fg_db)
		else:
			wurst_prepare_started = time.perf_counter() if profile else 0.0
			activities_fresh = copy.deepcopy(activities)
			if profile:
				_print_profile_timing(
					f"[{scenario}] wurst deepcopy",
					time.perf_counter() - wurst_prepare_started,
				)

		# Extract all additional LCIs needed for the parametrization
		additional_started = time.perf_counter() if profile else 0.0
		additional_activities = extract_additional_lcis(
			bg_db=effective_bg_db,
			parameters_dict=parameters[scenario],
		)
		if profile:
			_print_profile_timing(f"[{scenario}] extract_additional_lcis", time.perf_counter() - additional_started)

		# Merge the additional LCIs with the (foreground) database
		extend_started = time.perf_counter() if profile else 0.0
		activities_fresh.extend(additional_activities)
		if profile:
			_print_profile_timing(f"[{scenario}] merge additional activities", time.perf_counter() - extend_started)

		# Apply the parameter assumptions to the relevant activities in the database
		apply_started = time.perf_counter() if profile else 0.0
		parametrized_activities = apply_parameters(
			activities_fresh,
			parameters[scenario],
			effective_bg_db,
		)
		if profile:
			_print_profile_timing(f"[{scenario}] apply_parameters total", time.perf_counter() - apply_started)

		# For brightway mode create a new database name for each scenario
		export_name = None
		if original_format == "brightway" and isinstance(fg_db, str):
			export_name = f"{fg_db}_{scenario}"

		# Export the modified activities back to the original format (brightway)
		export(parametrized_activities, effective_bg_db, original_format, db_name=export_name)
		all_parametrized[scenario] = parametrized_activities

	if profile:
		_print_profile_timing("parametrize_inventories total", time.perf_counter() - pipeline_started)

	return all_parametrized
