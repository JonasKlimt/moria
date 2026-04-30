import pytest

from lci_model.extract.extract_parameters import extract_parameter_excel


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


def test_extract_parameter_excel_prints_only_selected_scenario(test_excel_filepath, capsys):
    """When a specific scenario is provided, print only that scenario's extraction count."""
    all_scenarios = extract_parameter_excel(test_excel_filepath)
    selected_scenario = next(iter(all_scenarios.keys()))

    capsys.readouterr()
    extract_parameter_excel(test_excel_filepath, scenario_name=selected_scenario)
    captured = capsys.readouterr()

    scenario_lines = [
        line
        for line in captured.out.splitlines()
        if line.startswith('For scenario "')
    ]
    assert len(scenario_lines) == 1
    assert f'For scenario "{selected_scenario}"' in scenario_lines[0]


def test_extract_parameter_excel_prints_all_scenarios_when_all(test_excel_filepath, capsys):
    """When scenario_name is 'all', print extraction counts for all scenarios."""
    all_scenarios = extract_parameter_excel(test_excel_filepath)
    expected_count = len(all_scenarios)

    capsys.readouterr()
    extract_parameter_excel(test_excel_filepath, scenario_name="all")
    captured = capsys.readouterr()

    scenario_lines = [
        line
        for line in captured.out.splitlines()
        if line.startswith('For scenario "')
    ]
    assert len(scenario_lines) == expected_count
