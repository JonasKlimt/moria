import bw2data as bd

from lci_model import extract_activity_db, extract_parameter_excel
from lci_model.transform.parametrization import (
    load_yaml, 
    load_stage_aliases, 
    apply_parameters,
    MAPPING_FILE
)


def test_excel_filepath():
    """Provide the path to the test Excel file"""
    return r"C:\Users\jonas\OneDrive - Universiteit Leiden\RAWCLIC\parametrized_LCI_model\parametrized_lci_model_mineralsupplychain\tests\test_parameter_template.xlsx"


class TestLoadYAML:
    """Test correct loading of YAML configuration files"""

    def test_load_yaml_with_parameter_mapping(self):
        """Test load_yaml function with parameter_mapping.yml"""
        result = load_yaml(MAPPING_FILE)

        # Check it returns a dict
        assert isinstance(result, dict)


    def test_load_stage_aliases(self):
        """Test load_stage_aliases function"""
        result = load_stage_aliases()
        
        # Check it returns a dict
        assert isinstance(result, dict)

        # Check specific content
        assert "[M]" in result["mining"]
        assert "[C]" in result["concentration"]
        assert "[M+C+P+R]" in result["all"]


class TestApplyParameterMapping:
    """Test apply_parameter_mapping with actual YAML data"""
    
    def test_apply_parameters_to_energy_flow_mining_stage(self, capsys):
        """Test applying parameter 1 to energy flow in mining stage"""

        # import activity in ws format
        bd.projects.set_current('test_paramLCImodel')
        activities, format_type = extract_activity_db("Niobium")

        parameter_values = extract_parameter_excel(test_excel_filepath())
        scenario_params = parameter_values["scenario 1"] # TODO: integrate scenario selection into code. Ideally different versions of the activitiy databases are created per scenario
        
        result = apply_parameters(activities, scenario_params)
        
        # All flows containing 'diesel' or 'lime' should be zero; all others should stay non-zero
        for activity in result:
            for exchange in activity.get("exchanges", []):
                exchange_name = exchange.get("name", "").lower()
                # test energy efficiency
                if "diesel" in exchange_name or "electricity" in exchange_name:
                    assert exchange["amount"] == 0, f"Flow '{exchange['name']}' should have amount 0"
                # test material efficiency
                elif "lime" in exchange_name or "chemical" in exchange_name:
                    assert exchange["amount"] == 0, f"Flow '{exchange['name']}' should have amount 0"
                # test water circularity
                elif "water" in exchange_name and exchange.get("type") == "biosphere":
                    assert exchange["amount"] == 0, f"Flow '{exchange['name']}' should have amount 0"
                # else:
                #     assert exchange["amount"] != 0, f"Flow '{exchange['name']}' should remain non-zero"

        # Capture printed modifications count from the same call
        out, _ = capsys.readouterr()
        assert "Modified 26 exchanges" in out
