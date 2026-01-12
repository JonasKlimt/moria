import bw2data as bd

from lci_model import extract_activity_db


def _extract_niobium():
    """Helper function to extract Niobium database"""
    bd.projects.set_current('test_paramLCImodel')
    return extract_activity_db("Niobium")


def test_extract():
    """Test that extract returns non-empty data"""
    result, format_type = _extract_niobium()
    assert result is not None
    assert len(result) > 0
    assert format_type == "brightway"


# TODO: change this into better approach (see extract_parameter_lcis.ipynb)
def test_extract_contains_test_activity():
    """Test that Niobium database contains test activity"""
    result, format_type = _extract_niobium()
    test_activity_found = any(activity.get("name") == "test activity" for activity in result)
    assert test_activity_found, "Activity 'test activity' not found in Niobium database"


# TODO: test check_db_format function with wurst input