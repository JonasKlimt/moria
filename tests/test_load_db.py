import bw2data as bd

from lci_model import load


def test_load():
    """Test that load returns non-empty data"""
    bd.projects.set_current('test_paramLCImodel')
    result, format_type = load("Niobium")
    assert result is not None
    assert len(result) > 0
    assert format_type == "brightway"

# TODO: test check_db_format function with wurst input