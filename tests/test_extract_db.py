import bw2data as bd

from lci_model import extract_activity_db


def test_extract():
    """Test that extract returns non-empty data"""
    bd.projects.set_current('test_paramLCImodel')
    result, format_type = extract_activity_db("Niobium")
    assert result is not None
    assert len(result) > 0
    assert format_type == "brightway"

# TODO: test check_db_format function with wurst input