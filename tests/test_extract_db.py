import bw2data as bd

from simplm_parametrization.extract.extract_db import extract_activity_db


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


# TODO:
# - test check_db_format function with wurst input
# - add tests for checking content of extracted data?