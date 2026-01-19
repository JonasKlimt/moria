"""Tests for extract_additional_lcis module."""

import pytest
from pathlib import Path
from lci_model.extract.extract_additional_lcis import extract_additional_lcis


class TestExtractAdditionalLCIs:
    """Test suite for extract_additional_lcis function."""
    
    @pytest.fixture
    def excel_filepath(self):
        """Return path to the additional_inventories.xlsx file."""
        return Path(__file__).parent.parent / "lci_model" / "data" / "additional_inventories.xlsx"
    
    @pytest.fixture
    def extracted_data(self, excel_filepath):
        """Extract data once and cache for all tests."""
        return extract_additional_lcis(excel_filepath)
    
    def test_extract_additional_lcis_file_exists(self, excel_filepath):
        """Test that the Excel file exists at the expected location."""
        assert excel_filepath.exists(), f"Excel file not found at {excel_filepath}"
    
    def test_extract_additional_lcis_returns_list(self, extracted_data):
        """Test that extract_additional_lcis returns a list."""
        assert isinstance(extracted_data, list), "Should return a list"

    def test_extract_additional_lcis_content_not_empty(self, extracted_data):
        """Test that the Excel file contains data."""
        assert len(extracted_data) > 0, "Excel file should contain at least one activity"

    def test_extract_additional_lcis_activity_structure(self, extracted_data):
        """Test that returned activities have the correct structure."""
        if extracted_data:  # Only test if there are activities
            activity = extracted_data[0]
            
            # Check required fields
            assert "name" in activity
            assert "reference product" in activity
            assert "location" in activity
            assert "amount" in activity
            assert "unit" in activity
            assert "comment" in activity
            assert "exchanges" in activity
            
            # Check types
            assert isinstance(activity["name"], str)
            assert isinstance(activity["reference product"], str)
            assert isinstance(activity["location"], str)
            assert isinstance(activity["amount"], (int, float))
            assert isinstance(activity["unit"], str)
            assert isinstance(activity["comment"], str)
            assert isinstance(activity["exchanges"], list)
    
    def test_extract_additional_lcis_exchange_structure(self, extracted_data):
        """Test that exchanges have the correct structure."""
        # Find an activity with exchanges
        activity_with_exchanges = None
        for activity in extracted_data:
            if activity["exchanges"]:
                activity_with_exchanges = activity
                break
        
        if activity_with_exchanges:
            exchange = activity_with_exchanges["exchanges"][0]
            
            # Check required fields
            assert "name" in exchange
            assert "reference product" in exchange
            assert "unit" in exchange
            assert "amount" in exchange
            assert "location" in exchange
            assert "type" in exchange
            # assert "categories" in exchange
            
            # Check types
            assert isinstance(exchange["name"], str)
            assert isinstance(exchange["reference product"], str)
            assert isinstance(exchange["unit"], str)
            assert isinstance(exchange["amount"], (int, float))
            assert isinstance(exchange["location"], str)
            assert isinstance(exchange["type"], str)
            # assert isinstance(exchange["categories"], list)
