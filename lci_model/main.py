"""This script stores the entry point function to be used when importing the package."""

from typing import Dict, List

from lci_model import extract_activity_db, extract_parameter_excel, apply_parameters, export

# specifies that only update_metals is accessible when importing the package
__all__ = ["update_metals"]


def update_metals(db: str, excel_filepath: str, scenario_name: str = "all") -> 'List[Dict] | Dict[str, List[Dict]]':
	"""
	Complete parametrization pipeline: load, transform (parametrize and apply parameters), export.

	Args:
		db (str):
			- A list of dictionaries in wurst format.
			- A brightway2 (bw2) Database name string.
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
	# Convert input database to wurst format if necessary and remember original format
	activities, original_format = extract_activity_db(db)
	# Extract parameters from Excel file
	parameters = extract_parameter_excel(excel_filepath)

	# If a specific scenario is provided, apply only that one
	if scenario_name != "all":
		# Apply parameters for the specified scenario
		parametrized_activities = apply_parameters(activities, parameters[scenario_name])
		# Export the parametrized database: For brightway input, this exports back to brightway
		export(parametrized_activities, original_format, db_name=db + "_" + scenario_name)
		return parametrized_activities
	# If "all" scenarios are to be applied, loop over all scenarios, and store results in a dictionary
	else:
		all_parametrized = {}
		for scenario in parameters.keys():
			# Re-extract fresh copy of activities for each scenario to avoid cumulative changes
			activities_fresh, _ = extract_activity_db(db)
			# Apply parameters for this scenario
			parametrized_activities = apply_parameters(activities_fresh, parameters[scenario])
			# Export the parametrized database: For brightway input, this exports each scenario as a separate
			# database back to brightway
			export(parametrized_activities, original_format, db_name=db + "_" + scenario)
			all_parametrized[scenario] = parametrized_activities
		return all_parametrized
