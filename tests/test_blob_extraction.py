# tests/test_blob_extraction.py
"""Tests for text-blob fallback extraction (malformed single-cell CSVs)."""
from prime.tools.financials_tools import extract_from_text_blob


def test_extracts_total_assets_from_blob():
    blob = """BALANCE SHEET AS AT 31 DECEMBER 2022
    (₹ in million)
    TotalEquityandLiabilities 89,787.4 82,341.3
    TotalAssets 89,787.4 82,341.3
    TotalEquity 24,591.7 19,463.8
    """
    results = extract_from_text_blob(blob, "test.csv", 50, "₹ M")
    assert len(results) > 0
    # Should find at least total_assets
    found_fields = set()
    for period, fields in results.items():
        found_fields.update(fields.keys())
    assert "total_assets" in found_fields


def test_extracts_equity_from_blob():
    blob = """BALANCE SHEET FY 2022
    (₹ in Crores)
    Total Equity 2459.17 1946.38
    Total Assets 8978.74 8234.13
    """
    results = extract_from_text_blob(blob, "test.csv", 50, "₹ Cr")
    found_fields = set()
    for period, fields in results.items():
        found_fields.update(fields.keys())
    assert "total_equity" in found_fields
    assert "total_assets" in found_fields


def test_empty_blob_returns_empty():
    results = extract_from_text_blob("", "test.csv", 1, "₹")
    assert results == {}


def test_no_years_returns_empty():
    results = extract_from_text_blob("Total Assets 1000", "test.csv", 1, "₹")
    assert results == {}
