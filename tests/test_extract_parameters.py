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
    for scenario, params in result.items():
        assert all(isinstance(k, str) for k in params.keys())  # All keys are strings
        assert all(isinstance(v, dict) for v in params.values())
        assert all("value" in v and "default" in v for v in params.values())


def test_extract_parameter_excel_includes_default_value(test_excel_filepath):
    """Test that each parameter contains a default value key from the default column."""
    result = extract_parameter_excel(test_excel_filepath)

    for _, params in result.items():
        for _, values in params.items():
            assert "default" in values
