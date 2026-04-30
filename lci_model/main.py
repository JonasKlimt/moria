"""This script stores the entry point function to be used when importing the package."""

from typing import Dict, List

from lci_model.extract.extract_db import extract_activity_db
from lci_model.extract.extract_parameters import extract_parameter_excel
from lci_model.extract.extract_additional_lcis import extract_additional_lcis
from lci_model.transform.parametrization import apply_parameters
from lci_model.load.export_db import export


def update_metals(fg_db: str, bg_db: str, excel_filepath: str, scenario_name: str = "all") -> 'List[Dict] | Dict[str, List[Dict]]':
	"""
	Complete parametrization pipeline: load, transform (parametrize and apply parameters), export.

	Args:
		fg_db (str):
			- A list of dictionaries in wurst format.
			- A brightway2 (bw2) Database name string.
		bg_db (str): A brightway2 (bw2) Database name string.
		excel_filepath (str): Path to the Excel file with parameter values.
		scenario_name (str, optional): Name of the scenario to apply from the Excel file.
			If "all" (default), applies all scenarios found in the Excel file.
			Each scenario will be exported as a separate database.
	Returns:
		List[Dict] or Dict[str, List[Dict]]:
			- If a specific scenario is provided, returns the parametrized activities for that scenario.
			- If "all", returns a dictionary mapping scenario names to their parametrized activities.
			- Each parametrized database which was given in brightway format is also exported back to
			  brightway (see export function).
	"""
# TODO: if wurst bg_db not given then fg_db also bg_db
# - fb and bg db can be string or dict (wurst)
# - 

	# Convert input database to wurst format if necessary and remember original format
	activities, original_format = extract_activity_db(fg_db)

	# Extract parameters from Excel file
	parameters = extract_parameter_excel(excel_filepath, scenario_name=scenario_name)

	# If a specific scenario is provided, apply only that one
	if scenario_name != "all":
		# Add additional inventories for active parameters only
		additional_activities = extract_additional_lcis(bg_db=bg_db, parameters_dict=parameters[scenario_name])
		activities.extend(additional_activities)
		# Apply parameters for the specified scenario
		parametrized_activities = apply_parameters(activities, parameters[scenario_name], bg_db)
		# Export the parametrized database: For brightway input, this exports back to brightway
		export(parametrized_activities, bg_db, original_format, db_name=fg_db + "_" + scenario_name)
		return parametrized_activities
	
	# If "all" scenarios are to be applied, loop over all scenarios, and store results in a dictionary
	else:
		all_parametrized = {}
		for scenario in parameters.keys():
			# Re-extract fresh copy of activities for each scenario to avoid cumulative changes
			activities_fresh, _ = extract_activity_db(fg_db)
			# Add additional inventories for active parameters only
			additional_activities = extract_additional_lcis(bg_db=bg_db, parameters_dict=parameters[scenario])
			activities_fresh.extend(additional_activities)
			# Apply parameters for this scenario
			parametrized_activities = apply_parameters(activities_fresh, parameters[scenario], bg_db)
			# Export the parametrized database: For brightway input, this exports each scenario as a
			# separate database back to brightway
			export(parametrized_activities, bg_db, original_format, db_name=fg_db + "_" + scenario)
			all_parametrized[scenario] = parametrized_activities
		return all_parametrized
