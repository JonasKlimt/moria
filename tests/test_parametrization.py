import bw2data as bd
import pytest
import copy

from lci_model import extract_activity_db, extract_parameter_excel, extract_additional_lcis
from lci_model.transform.parametrization import (
    load_yaml, 
    _load_stage_aliases, 
    apply_parameters,
    MAPPING_FILE
)
from lci_model.transform import handlers as parameter_handlers


TEST_EXCEL_FILEPATH = r"C:\Users\jonas\OneDrive - Universiteit Leiden\RAWCLIC\parametrized_LCI_model\parametrized_lci_model_mineralsupplychain\tests\test_parameter_template.xlsx"


@pytest.fixture(scope="module")
def base_activities():
    """Fixture to load activities database once for all tests"""
    bd.projects.set_current('test_paramLCImodel_bw2')
    activities, format_type = extract_activity_db("Niobium")
    return activities


@pytest.fixture(scope="module")
def parameter_values():
    """Fixture to load parameter values once for all tests"""
    return extract_parameter_excel(TEST_EXCEL_FILEPATH)


@pytest.fixture(scope="module")
def background_db():
    """Background database name used for linking exchanges."""
    return "ecoinvent-3.10-cutoff"


class TestLoadYAML:
    """Test correct loading of YAML configuration files"""

    def test_load_yaml_with_parameter_mapping(self):
        """Test load_yaml function with parameter_mapping.yml"""
        result = load_yaml(MAPPING_FILE)

        # Check it returns a dict
        assert isinstance(result, dict)


    def test_load_stage_aliases(self):
        """Test load_stage_aliases function"""
        result = _load_stage_aliases()
        
        # Check it returns a dict
        assert isinstance(result, dict)

        # Check specific content
        assert "[M]" in result["mining"]
        assert "[C]" in result["concentration"]
        assert "[M+C+P+R]" in result["all"]


class TestApplyParameterMapping:
    """Test apply_parameter_mapping with actual YAML data"""
    
    # Define which exchanges to track: list of search keys
    # For exchanges with type conditions, use tuples: (name_keyword, type_value)
    EXCHANGE_SEARCH_KEYS = [
        "diesel",
        "electricity",
        "lime",
        "chemical",
        ("water", "biosphere"),  # (name_keyword, type_condition)
    ]
    
    @classmethod
    def _matches_exchange_filter(cls, exchange_name, exchange):
        """Check if an exchange matches any of the defined search keys"""
        for key in cls.EXCHANGE_SEARCH_KEYS:
            if isinstance(key, tuple):
                # Tuple format: (name_keyword, type_value)
                name_keyword, type_value = key
                if name_keyword in exchange_name and exchange.get("type") == type_value:
                    return True
            else:
                # Simple string keyword match
                if key in exchange_name:
                    return True
        return False
    
    @pytest.fixture(scope="class")
    def setup_data(self, base_activities, parameter_values, background_db):
        """Setup fixture that provides original activities, modified results, and original values for a specific scenario
        
        Args:
            base_activities: Fixture providing the base activities database
            parameter_values: Fixture providing parameter values for all scenarios
            
        Returns:
            dict: Dictionary with scenario data including 'result' and 'original_values'
        """
        def _setup_scenario(scenario_name):
            """Setup data for a specific scenario"""
            if scenario_name not in parameter_values:
                raise ValueError(f"Scenario '{scenario_name}' not found in parameter values. Available: {list(parameter_values.keys())}")
            
            activities = copy.deepcopy(base_activities)
            
            # Store original values before modification
            original_values = {}
            for i, activity in enumerate(activities):
                for j, exchange in enumerate(activity.get("exchanges", [])):
                    exchange_name = exchange.get("name", "").lower()
                    if self._matches_exchange_filter(exchange_name, exchange):
                        key = (i, j, exchange.get("name"))
                        original_values[key] = exchange["amount"]
            
            scenario_params = parameter_values[scenario_name]

            additional_activities = extract_additional_lcis()
            activities.extend(additional_activities)

            result = apply_parameters(activities, scenario_params, background_db)
            
            return {
                "result": result,
                "original_values": original_values
            }
        
        return _setup_scenario
    
    def test_apply_parameters_efficiency_gains_scenario(self, setup_data):
        """Test applying parameters with efficiency gains - all exchanges should be reduced"""
        data = setup_data("test efficiency gains")
        result = data["result"]
        original_values = data["original_values"]
        
        # Check that modified values are lower than original values
        for i, activity in enumerate(result):
            for j, exchange in enumerate(activity.get("exchanges", [])):
                exchange_name = exchange.get("name", "").lower()
                key = (i, j, exchange.get("name"))
                
                # test energy efficiency
                if "diesel" in exchange_name or "electricity" in exchange_name:
                    if key in original_values:
                        assert exchange["amount"] < original_values[key], \
                            f"Flow '{exchange['name']}' should be reduced (was {original_values[key]}, now {exchange['amount']})"
                # test material efficiency
                elif "lime" in exchange_name or "chemical" in exchange_name:
                    if key in original_values:
                        assert exchange["amount"] < original_values[key], \
                            f"Flow '{exchange['name']}' should be reduced (was {original_values[key]}, now {exchange['amount']})"
                # test water circularity
                elif "water" in exchange_name and exchange.get("type") == "biosphere":
                    if key in original_values:
                        assert exchange["amount"] < original_values[key], \
                            f"Flow '{exchange['name']}' should be reduced (was {original_values[key]}, now {exchange['amount']})"

    def test_apply_parameters_mine_electrification(self, setup_data):
        """Test applying parameters with mine electrification - electricity exchanges should increase"""
        data = setup_data("test mine electrification")
        result = data["result"]
        original_values = data["original_values"]
        
        # Check that electricity values are higher than original values
        for i, activity in enumerate(result):
            for j, exchange in enumerate(activity.get("exchanges", [])):
                exchange_name = exchange.get("name", "").lower()
                key = (i, j, exchange.get("name"))
                
                if "electricity" in exchange_name:
                    if key in original_values:
                        assert exchange["amount"] > original_values[key], \
                            f"Flow '{exchange['name']}' should be increased (was {original_values[key]}, now {exchange['amount']})"
    
    def test_additional_inventory_import(self, setup_data):
        """Test applying parameters with bioleaching - bioleaching exchanges should be added"""
        data = setup_data("test bioleaching")
        result = data["result"]

        # Verify that "test activity" exists in the database
        test_activity_found = any(
            activity.get("name", "").lower() == "test activity"
            for activity in result
        )
        assert test_activity_found, "No activity named 'test activity' found in the database. Please ensure the test data is set up correctly."
        

    def test_apply_parameters_bioleaching(self, setup_data):
        """Test applying parameters with bioleaching - bioleaching exchanges should be added"""
        data = setup_data("test bioleaching")
        result = data["result"]

        # Check that bioleaching exchanges are present
        bioleaching_found = False
        bioleaching_amount = 0
        for activity in result:
            for exchange in activity.get("exchanges", []):
                exchange_name = exchange.get("name", "").lower()
                
                if "test activity" in exchange_name and exchange.get("type") == "technosphere":
                    bioleaching_found = True
                    bioleaching_amount = exchange.get("amount", 0)
                    break
            if bioleaching_found:
                break
        
        assert bioleaching_found and bioleaching_amount != 0, "Bioleaching exchange should be added and have a non-zero amount"


    def test_apply_parameters_reductant_substitution(self, setup_data):
        """Test applying parameters with reductant substitution - coal exchanges should decrease, hydrogen increase"""
        data = setup_data("test reductant substitution")
        result = data["result"]
        original_values = data["original_values"]
        
        # First pass: identify activities with coke and check if they have hydrogen
        activities_with_coke = set()
        activities_with_hydrogen = {}
        
        for i, activity in enumerate(result):
            has_coke = False
            hydrogen_exchanges = []
            
            for j, exchange in enumerate(activity.get("exchanges", [])):
                exchange_name = exchange.get("name", "").lower()
                if "coke" in exchange_name:
                    has_coke = True
                    activities_with_coke.add(i)
                elif "hydrogen" in exchange_name:
                    hydrogen_exchanges.append((j, exchange))
            
            if has_coke and hydrogen_exchanges:
                activities_with_hydrogen[i] = hydrogen_exchanges
        
        # Assert that hydrogen exchanges exist in activities with coke
        assert activities_with_hydrogen, "No activities found with both coke and hydrogen exchanges"
        
        # Second pass: verify coke decrease and hydrogen increase (only where both exist)
        for i, activity in enumerate(result):
            for j, exchange in enumerate(activity.get("exchanges", [])):
                exchange_name = exchange.get("name", "").lower()
                key = (i, j, exchange.get("name"))
                
                if "coke" in exchange_name:
                    if key in original_values:
                        assert exchange["amount"] < original_values[key],  \
                            f"Flow '{exchange['name']}' should be reduced (was {original_values[key]}, now {exchange['amount']})"
                elif "hydrogen" in exchange_name:
                    # Only check hydrogen if it's in an activity that also has coke
                    if i in activities_with_hydrogen and key in original_values:
                        assert exchange["amount"] > original_values[key],  \
                            f"Flow '{exchange['name']}' should be increased (was {original_values[key]}, now {exchange['amount']})"
                        
    
    def test_on_site_renewable_energy_generation(self, setup_data):
        """Test applying parameters with on-site renewable energy generation."""
        data = setup_data("test on-site renewable energy")
        result = data["result"]

        target_name = "electricity production, renewable energy system, on-site, with lfp battery storage"

        matching_amounts = []
        for activity in result:
            for exchange in activity.get("exchanges", []):
                exchange_name = exchange.get("name", "").lower()
                if target_name in exchange_name and exchange.get("type") == "technosphere":
                    matching_amounts.append(exchange.get("amount", 0))

        assert matching_amounts, (
            "Expected additional inventory exchange "
            "'electricity production, renewable energy system, on-site, with LFP battery storage' "
            "to be added."
        )
        assert any(amount != 0 for amount in matching_amounts), (
            "Expected at least one matching exchange amount to be non-zero."
        )

    
    def test_thermal_process_electrification(self, setup_data):
        """Test applying parameters with thermal process electrification - heat/fuel exchanges should decrease, electricity should increase"""
        data = setup_data("test thermal process electrification")
        result = data["result"]
        original_values = data["original_values"]

        # Check that heat/fuel exchanges are reduced and electricity is increased
        heat_fuel_found = False
        electricity_found = False

        for i, activity in enumerate(result):
            for j, exchange in enumerate(activity.get("exchanges", [])):
                exchange_name = exchange.get("name", "").lower()
                key = (i, j, exchange.get("name"))

                if ("light fuel oil" in exchange_name or "liquefied petroleum gas" in exchange_name) and exchange.get("type") == "technosphere":
                    if key in original_values:
                        assert exchange["amount"] < original_values[key],  \
                            f"Flow '{exchange['name']}' should be reduced (was {original_values[key]}, now {exchange['amount']})"
                    heat_fuel_found = True
                elif "electricity" in exchange_name and exchange.get("type") == "technosphere":
                    if key in original_values:
                        assert exchange["amount"] > original_values[key],  \
                            f"Flow '{exchange['name']}' should be increased (was {original_values[key]}, now {exchange['amount']})"
                    electricity_found = True

        assert heat_fuel_found, "Heat/fuel exchanges should be reduced"
        assert electricity_found, "Electricity exchanges should be increased"


def test_apply_parameters_passes_default_to_handler():
    """Verify default value is passed from extracted parameters to handlers."""
    captured = {}

    def _test_handler(activity, exchange, activities, parameter_value, bg_db, parameter_default_value=None):
        captured["value"] = parameter_value
        captured["default"] = parameter_default_value

    original_handler = parameter_handlers.PARAMETER_HANDLERS.get("energy efficiency")
    parameter_handlers.PARAMETER_HANDLERS["energy efficiency"] = _test_handler

    try:
        activities = [{
            "name": "test activity [M]",
            "exchanges": [{"name": "diesel", "amount": 1.0, "type": "technosphere"}],
        }]
        parameter_values = {
            "energy efficiency": {"value": 0.2, "default": 0.1},
        }

        apply_parameters(activities, parameter_values, "test-bg")

        assert captured["value"] == 0.2
        assert captured["default"] == 0.1
    finally:
        if original_handler is not None:
            parameter_handlers.PARAMETER_HANDLERS["energy efficiency"] = original_handler


    # def test_new_scenario(self, setup_data):
    #     result = setup_data["scenario_name"]["result"]
    #     original_values = setup_data["scenario_name"]["original_values"]
        
    #     # Your verification logic here