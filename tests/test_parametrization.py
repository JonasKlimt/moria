import copy
from pathlib import Path

import bw2data as bd
import pytest

from simplm_parametrization.extract.extract_db import extract_activity_db
from simplm_parametrization.extract.extract_parameters import extract_parameter_excel
from simplm_parametrization.extract import extract_additional_lcis
from simplm_parametrization.transform.parametrization import (
    load_yaml, 
    _load_stage_aliases, 
    _load_material_aliases,
    _apply_parameter_handlers,
    apply_parameters,
    MAPPING_FILE
)
from simplm_parametrization.transform import handlers as parameter_handlers


TEST_EXCEL_FILEPATH = Path(__file__).with_name("test_parameter_template.xlsx")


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

    def test_load_material_aliases(self):
        """Test load_material_aliases function."""
        result = _load_material_aliases()

        assert isinstance(result, dict)
        assert "Nickel (Ni) ore mining and concentration (GFEM route)" in result["nickel sulfide"]
        assert "Nickel (Ni) ore mining and concentration (for FeNi)" in result["nickel laterite"]


class TestApplyParameterMapping:
    """Test apply_parameter_mapping with actual YAML data"""
    
    # Define which exchanges to track: list of search keys
    # For exchanges with type conditions, use tuples: (name_keyword, type_value)
    EXCHANGE_SEARCH_KEYS = [
        "diesel",
        "electricity",
        "light fuel oil",
        "liquefied petroleum gas",
        "heat, district or industrial, natural gas",
        "natural gas, high pressure",
        "natural gas, low pressure",
        "natural gas, liquefied",
        "heavy fuel oil",
        "hydrogen",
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
    def setup_data(self, parameter_values, background_db):
        """Setup fixture that provides original activities, modified results, and original values for a specific scenario.

        Args:
            parameter_values: Fixture providing parameter values for all scenarios

        Returns:
            dict: Dictionary with scenario data including 'result' and 'original_values'
        """
        def _setup_scenario(scenario_name, db_name, bw_project):
            """Setup data for a specific scenario, database name, and brightway project.
            
            Args:
                scenario_name (str): Name of the scenario to set up
                db_name (str): Name of the database to extract activities from
                bw_project (str): Name of the Brightway project to use !!! might require changing the environment setup for testing !!!
            
            """
            if scenario_name not in parameter_values:
                raise ValueError(f"Scenario '{scenario_name}' not found in parameter values. Available: {list(parameter_values.keys())}")

            bd.projects.set_current(bw_project)
            activities, _ = extract_activity_db(db_name)
            activities = copy.deepcopy(activities)
            baseline_activity_count = len(activities)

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
                "original_values": original_values,
                "baseline_activity_count": baseline_activity_count,
            }

        return _setup_scenario
    
    def test_apply_parameters_efficiency_gains_scenario(self, setup_data):
        """Test applying parameters with efficiency gains - all exchanges should be reduced"""
        data = setup_data("test efficiency gains", db_name="Niobium", bw_project="test_paramLCImodel_bw2")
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
        data = setup_data("test mine electrification", db_name="Niobium", bw_project="test_paramLCImodel_bw2")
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

    def test_apply_parameters_bioleaching(self, setup_data):
        """Test applying parameters with bioleaching - bioleaching exchanges should be added"""
        data = setup_data("test bioleaching", db_name="Nickel_w_ecoinvent", bw_project="test_paramLCImodel")
        result = data["result"]

        # Check that bioleaching exchanges are present
        bioleaching_found = False
        bioleaching_amount = 0
        for activity in result:
            for exchange in activity.get("exchanges", []):
                exchange_name = exchange.get("name", "").lower()
                
                if "bioleaching" in exchange_name and exchange.get("type") == "technosphere":
                    bioleaching_found = True
                    bioleaching_amount = exchange.get("amount", 0)
                    break
            if bioleaching_found:
                break
        
        assert bioleaching_found and bioleaching_amount != 0, "Bioleaching exchange should be added and have a non-zero amount"


    def test_apply_parameters_reductant_substitution(self, setup_data):
        """Test applying parameters with reductant substitution - coal exchanges should decrease, hydrogen increase"""
        data = setup_data("test reductant substitution", db_name="Niobium", bw_project="test_paramLCImodel_bw2")
        result = data["result"]
        original_values = data["original_values"]
        
        # First pass: identify activities with coke and check if they have hydrogen
        activities_with_coalcoke = set()
        activities_with_biocarbon = {}
        
        for i, activity in enumerate(result):
            has_coke = False
            biocarbon_exchanges = []
            
            for j, exchange in enumerate(activity.get("exchanges", [])):
                exchange_name = exchange.get("name", "").lower()
                if "coke" in exchange_name:
                    has_coke = True
                    activities_with_coalcoke.add(i)
                elif "pelletized biocarbon" in exchange_name:
                    biocarbon_exchanges.append((j, exchange))
            
            if has_coke and biocarbon_exchanges:
                activities_with_biocarbon[i] = biocarbon_exchanges
        
        # Assert that biocarbon exchanges exist in activities with coke
        assert activities_with_biocarbon, "No activities found with both coke and biocarbon exchanges"
        
        # Second pass: verify coke decrease and biobased reductant increase (only where both exist)
        for i, activity in enumerate(result):
            for j, exchange in enumerate(activity.get("exchanges", [])):
                exchange_name = exchange.get("name", "").lower()
                key = (i, j, exchange.get("name"))
                
                if "coke" in exchange_name:
                    if key in original_values:
                        assert exchange["amount"] < original_values[key],  \
                            f"Flow '{exchange['name']}' should be reduced (was {original_values[key]}, now {exchange['amount']})"
                elif "pelletized biocarbon" in exchange_name:
                    # Only check pelletized biocarbon if it's in an activity that also has coke
                    if i in activities_with_biocarbon and key in original_values:
                        assert exchange["amount"] > original_values[key],  \
                            f"Flow '{exchange['name']}' should be increased (was {original_values[key]}, now {exchange['amount']})"
                        
    
    def test_on_site_renewable_electricity_generation(self, setup_data):
        """Test applying parameters with on-site renewable electricity generation."""
        data = setup_data("test on-site renewable electricity", db_name="Niobium", bw_project="test_paramLCImodel")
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

    
    def test_low_t_heat_electrification(self, setup_data):
        """Test applying parameters with low T heat electrification - heat/fuel exchanges should decrease, electricity should increase"""
        data = setup_data("test low T heat electrification", db_name="Niobium", bw_project="test_paramLCImodel_bw2")
        result = data["result"]
        original_values = data["original_values"]

        # Check that heat/fuel exchanges are reduced and electricity is increased
        heat_fuel_found = False
        heat_fuel_reduction_checked = False
        electricity_found = False

        for i, activity in enumerate(result):
            for j, exchange in enumerate(activity.get("exchanges", [])):
                exchange_name = exchange.get("name", "").lower()
                key = (i, j, exchange.get("name"))

                if ("light fuel oil" in exchange_name or "liquefied petroleum gas" in exchange_name) and exchange.get("type") == "technosphere":
                    if key in original_values:
                        assert exchange["amount"] < original_values[key],  \
                            f"Flow '{exchange['name']}' should be reduced (was {original_values[key]}, now {exchange['amount']})"
                        heat_fuel_reduction_checked = True
                    heat_fuel_found = True
                elif "electricity" in exchange_name and exchange.get("type") == "technosphere":
                    if key in original_values:
                        assert exchange["amount"] > original_values[key],  \
                            f"Flow '{exchange['name']}' should be increased (was {original_values[key]}, now {exchange['amount']})"
                    electricity_found = True

        # If there are no targeted heat/fuel exchanges in this dataset, there is nothing to substitute.
        if heat_fuel_found:
            assert heat_fuel_reduction_checked, "Heat/fuel exchanges were found but could not be compared to baseline values"
            assert electricity_found, "Electricity exchanges should be increased"


    def test_high_t_heat_generation_via_h2(self, setup_data):
        """Test applying parameters with high T heat generation via H2 - fossil heat/fuel exchanges should decrease, hydrogen-related exchanges should be added/increased"""
        data = setup_data("test high T heat generation via H2", db_name="Nickel_w_ecoinvent", bw_project="test_paramLCImodel")
        result = data["result"]
        original_values = data["original_values"]
        baseline_activity_count = data["baseline_activity_count"]

        # Check that targeted fossil heat/fuel exchanges are reduced and hydrogen-related exchanges exist
        fossil_heat_fuel_found = False
        fossil_heat_fuel_reduction_checked = False
        hydrogen_exchange_found = False

        for i, activity in enumerate(result[:baseline_activity_count]):
            for j, exchange in enumerate(activity.get("exchanges", [])):
                exchange_name = exchange.get("name", "").lower()
                key = (i, j, exchange.get("name"))

                if (
                    "heat, district or industrial, natural gas" in exchange_name
                    or "natural gas, high pressure" in exchange_name
                    or "natural gas, low pressure" in exchange_name
                    or "natural gas, liquefied" in exchange_name
                    or "heavy fuel oil" in exchange_name
                ) and exchange.get("type") == "technosphere":
                    if key in original_values:
                        assert exchange["amount"] < original_values[key],  \
                            f"Flow '{exchange['name']}' should be reduced (was {original_values[key]}, now {exchange['amount']})"
                        fossil_heat_fuel_reduction_checked = True
                    fossil_heat_fuel_found = True
                elif (
                    "hydrogen, gaseous, low pressure" in exchange_name
                    or "heat production, from hydrogen" in exchange_name
                    ) and exchange.get("type") == "technosphere":
                    if key in original_values:
                        assert exchange["amount"] > original_values[key],  \
                            f"Flow '{exchange['name']}' should be increased (was {original_values[key]}, now {exchange['amount']})"
                    else:
                        assert exchange.get("amount", 0) > 0, \
                            f"Flow '{exchange['name']}' should be added with a non-zero amount"
                    hydrogen_exchange_found = True

        # If there are no targeted fossil heat/fuel exchanges in this dataset, there is nothing to substitute.
        if fossil_heat_fuel_found:
            assert fossil_heat_fuel_reduction_checked, "Fossil heat/fuel exchanges were found but could not be compared to baseline values"
            assert hydrogen_exchange_found, "Hydrogen-related exchanges should be added or increased"


    def test_ore_grade_nickel(self, setup_data):
        """Test applying parameters for ore grade nickel scenarios - all input exchanges in target
        datasets should increase when a below-default ore grade is applied."""
        data = setup_data("test ore grade nickel", db_name="Nickel_w_ecoinvent", bw_project="test_paramLCImodel")
        result = data["result"]
        original_values = data["original_values"]
        
        relevant_materials = ["[M] Nickel (Ni) ore mining (for NiSO4)",
                              "[C] Ni ore concentration (for NiSO4)",
                              "[M+C] Nickel (Ni) ore mining and concentration (GFEM route)",
                              "[M+C+P+R] Nickel (Ni) class 1 production - High Pressure Acid Leaching (HPAL)"
                            ]
        
        modifications_found = False

        for i, activity in enumerate(result):
            activity_name = activity.get("name", "")  # keep original case for matching
            
            if any(material in activity_name for material in relevant_materials):
                for j, exchange in enumerate(activity.get("exchanges", [])):
                    exchange_name = exchange.get("name", "").lower()
                    key = (i, j, exchange.get("name"))
                    
                    if self._matches_exchange_filter(exchange_name, exchange):
                        modifications_found = True
                        if key in original_values:
                            assert exchange["amount"] > original_values[key],  \
                                f"Flow '{exchange['name']}' in activity '{activity['name']}' should be increased (was {original_values[key]}, now {exchange['amount']})"
                            
        assert modifications_found, "No modifications found for ore grade nickel scenarios"


    def test_tailings_backfilling(self, setup_data):
        """Test applying parameters for tailings backfilling - targeted material exchanges should be reduced and backfilling-related exchanges should be added/increased."""
        data = setup_data("test tailings backfilling", db_name="Nickel_w_ecoinvent", bw_project="test_paramLCImodel")
        result = data["result"]
        original_values = data["original_values"]

        for i, activity in enumerate(result):
            for j, exchange in enumerate(activity.get("exchanges", [])):
                exchange_name = exchange.get("name", "").lower()
                key = (i, j, exchange.get("name"))

                if "sulfidic tailings" in exchange_name and exchange.get("type") == "technosphere":
                    if key in original_values:
                        assert exchange["amount"] < original_values[key], \
                            f"Flow '{exchange['name']}' in activity '{activity['name']}' should be reduced (was {original_values[key]}, now {exchange['amount']})"
                elif "tailings backfilling" in exchange_name and exchange.get("type") == "technosphere":
                    if key in original_values:
                        assert exchange["amount"] > original_values[key], \
                            f"Flow '{exchange['name']}' in activity '{activity['name']}' should be increased (was {original_values[key]}, now {exchange['amount']})"
                    else:
                        assert exchange.get("amount", 0) > 0, \
                            f"Flow '{exchange['name']}' should be added with a non-zero amount"

    # def test_new_scenario(self, setup_data):
    #     result = setup_data["scenario_name"]["result"]
    #     original_values = setup_data["scenario_name"]["original_values"]
        
    #     # Your verification logic here