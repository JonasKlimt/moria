import bw2data as bd

from lci_model import update_metals


# set bw2data project for testing
bd.projects.set_current('test_paramLCImodel')
test_db = "Niobium"
# Provide the path to the test Excel file
test_parameter_excel = r"C:\Users\jonas\OneDrive - Universiteit Leiden\RAWCLIC\parametrized_LCI_model\parametrized_lci_model_mineralsupplychain\tests\test_parameter_template.xlsx"
# Provide name of scenario to test
test_scenario_name = "test efficiency gains"


def test_update_metals():
    """Test the complete update_metals pipeline"""
    result = update_metals(test_db, test_parameter_excel, test_scenario_name)

    # modifed_db = extract_brightway2_databases([f"{test_db}_{test_scenario_name}"])

    # Check that result is a list of activities
    assert isinstance(result, list)
    assert len(result) > 0

    # Check that specific parameter values have been applied
    for activity in result:
        activity_name = activity.get("name", "").lower()
        for exchange in activity.get("exchanges", []):
            exchange_name = exchange.get("name", "").lower()
            amount = exchange.get("amount", None)

            # Example checks based on expected parameter effects
            if "diesel" in exchange_name and "mining" in activity_name:
                assert amount == 0.0  # Expect diesel in mining to be zeroed
            if "lime" in exchange_name and "concentration" in activity_name:
                assert amount == 0.0  # Expect lime in concentration to be zeroed

# TODO:
# - test with wurst
# - test with mutiple scenarios