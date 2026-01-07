import pytest

from lci_model import extract_parameter_excel


@pytest.fixture
def test_excel_filepath():
    """Provide the path to the test Excel file"""
    return r"C:\Users\jonas\OneDrive - Universiteit Leiden\RAWCLIC\parametrized_LCI_model\parametrized_lci_model_mineralsupplychain\tests\test_parameter_template.xlsx"

def test_extract_parameter_excel_returns_dict(test_excel_filepath):
    """Test that function returns a dictionary"""
    result = extract_parameter_excel(test_excel_filepath)
    assert isinstance(result, dict)

def test_extract_parameter_excel_correct_structure(test_excel_filepath):
    """Test that the returned dictionary has correct structure"""
    result = extract_parameter_excel(test_excel_filepath)
    
    assert len(result) > 0  # Has at least one scenario
    assert all(isinstance(v, dict) for v in result.values())  # All values are dicts

def test_extract_parameter_excel_all_scenarios_have_params(test_excel_filepath):
    """Test that all scenarios have the same parameters"""
    result = extract_parameter_excel(test_excel_filepath)
    
    if len(result) > 1:
        first_params = set(list(result.values())[0].keys())
        for scenario, params in result.items():
            assert set(params.keys()) == first_params


def test_extract_parameter_excel_values_not_none(test_excel_filepath):
    """Ensure no parameter values are None after loading."""
    result = extract_parameter_excel(test_excel_filepath)

    for scenario, params in result.items():
        for name, value in params.items():
            assert value is not None, f"Scenario '{scenario}' parameter '{name}' is None"