# tests/test_financials_extract.py
"""
Tests for financials extraction from tables.

Uses synthetic CSV tables as fixtures to avoid dependency on large PDFs.
"""
from pathlib import Path

import pytest

from prime.tools.financials_tools import (
    parse_number,
    detect_unit_from_text,
    extract_years_from_text,
    score_table_type,
    build_tables_index,
    build_financials,
    save_financials,
    load_financials,
    load_ratios,
    compute_ratios,
)


# ============================================================================
# Number Parsing Tests
# ============================================================================

class TestParseNumber:
    def test_simple_integer(self):
        val, _ = parse_number("1234")
        assert val == 1234.0

    def test_simple_float(self):
        val, _ = parse_number("1234.56")
        assert val == 1234.56

    def test_western_comma_format(self):
        val, _ = parse_number("1,234,567")
        assert val == 1234567.0

    def test_indian_comma_format(self):
        # Indian format: 1,23,456 (lakhs) or 12,34,567 (crores)
        val, _ = parse_number("1,23,456")
        assert val == 123456.0
        
        val, _ = parse_number("12,34,567")
        assert val == 1234567.0

    def test_parentheses_negative(self):
        val, _ = parse_number("(1234.56)")
        assert val == -1234.56

    def test_dash_as_zero(self):
        val, _ = parse_number("-")
        assert val == 0.0
        
        val, _ = parse_number("—")
        assert val == 0.0

    def test_nil_as_zero(self):
        val, _ = parse_number("Nil")
        assert val == 0.0

    def test_currency_symbol_stripped(self):
        val, _ = parse_number("₹1234")
        assert val == 1234.0
        
        val, _ = parse_number("$1234")
        assert val == 1234.0

    def test_percentage_stripped(self):
        val, _ = parse_number("14.5%")
        assert val == 14.5

    def test_invalid_returns_none(self):
        val, _ = parse_number("abc")
        assert val is None
        
        val, _ = parse_number("")
        assert val is None


# ============================================================================
# Unit Detection Tests
# ============================================================================

class TestUnitDetection:
    def test_crore_detection(self):
        unit, mult = detect_unit_from_text("₹ in Crores")
        assert unit == "₹ Cr"
        assert mult == 1e7
        
        unit, _ = detect_unit_from_text("(` in crore)")
        assert unit == "₹ Cr"

    def test_lakh_detection(self):
        unit, mult = detect_unit_from_text("₹ in Lakhs")
        assert unit == "₹ L"
        assert mult == 1e5

    def test_million_detection(self):
        unit, mult = detect_unit_from_text("₹ in Million")
        assert unit == "₹ M"
        assert mult == 1e6

    def test_plain_rupee(self):
        unit, _ = detect_unit_from_text("Amount in ₹")
        assert unit == "₹"

    def test_no_unit(self):
        unit, _ = detect_unit_from_text("Some text without currency")
        assert unit == "unit_not_specified"


# ============================================================================
# Year Detection Tests
# ============================================================================

class TestYearDetection:
    def test_fy_format(self):
        years = extract_years_from_text("FY 2022")
        assert "FY 2022" in years

    def test_fy_compact(self):
        years = extract_years_from_text("FY2022")
        assert "FY 2022" in years  # normalised form adds a space

    def test_range_format(self):
        years = extract_years_from_text("2021-22")
        assert "FY 2021-22" in years  # normalised form adds FY prefix

    def test_date_format(self):
        years = extract_years_from_text("Year ended 31 December 2022")
        assert any("2022" in y for y in years)

    def test_plain_year(self):
        years = extract_years_from_text("2022")
        assert "FY 2022" in years


# ============================================================================
# Table Type Scoring Tests
# ============================================================================

class TestTableTypeScoring:
    def test_pnl_detection(self):
        text = "Revenue from operations Total Income Profit after tax Finance costs"
        stmt_type, score = score_table_type(text)
        assert stmt_type == "pnl"
        assert score >= 3

    def test_balance_sheet_detection(self):
        text = "Total Assets Total Equity Non-current Assets Current Liabilities"
        stmt_type, score = score_table_type(text)
        assert stmt_type == "balance_sheet"
        assert score >= 3

    def test_low_score_no_type(self):
        text = "This is just some random text"
        stmt_type, score = score_table_type(text)
        assert stmt_type == ""


# ============================================================================
# Integration Tests with Fixtures
# ============================================================================

@pytest.fixture
def sample_extract_dir(tmp_path: Path):
    """Create a sample extract directory with synthetic tables."""
    extract_dir = tmp_path / "extract"
    tables_dir = extract_dir / "tables"
    tables_dir.mkdir(parents=True)
    
    # Create text.md with unit hint
    text_md = extract_dir / "text.md"
    text_md.write_text("""
    FINANCIAL STATEMENTS
    (₹ in million)
    Year ended 31 December 2022
    """, encoding="utf-8")
    
    # Create meta.json
    meta_json = extract_dir / "meta.json"
    meta_json.write_text('{"num_pages": 10, "num_tables": 3}', encoding="utf-8")
    
    # Create P&L table
    pnl_csv = tables_dir / "page_010_table_01.csv"
    pnl_csv.write_text("""Particulars,FY 2022,FY 2021
Revenue from operations,"168,969.6","147,405.9"
Other Income,"1,010.0","1,201.5"
Total Income,"169,979.6","148,607.4"
Total Expenses,"137,419.9","117,669.2"
Finance costs,"1,545.7","2,016.8"
Depreciation,"4,030.1","3,910.2"
Profit before tax,"32,559.7","28,573.2"
Tax expense,"8,654.5","7,389.1"
Profit after tax,"23,905.2","21,184.1"
""", encoding="utf-8")
    
    # Create Balance Sheet table
    bs_csv = tables_dir / "page_015_table_01.csv"
    bs_csv.write_text("""Particulars,FY 2022,FY 2021
Total Assets,"89,787.4","82,341.3"
Total Equity,"24,591.7","19,463.8"
Total Borrowings,"3,500.0","4,200.0"
Current Assets,"42,000.0","38,000.0"
Current Liabilities,"30,000.0","27,000.0"
""", encoding="utf-8")

    # Create Cash Flow table
    cf_csv = tables_dir / "page_020_table_01.csv"
    cf_csv.write_text("""Particulars,FY 2022,FY 2021
Net cash from operating activities,"30,120.5","27,980.3"
Net cash from investing activities,"-12,340.0","-10,100.0"
Net cash from financing activities,"-4,500.0","-6,750.0"
Net increase in cash and cash equivalents,"13,280.5","11,130.3"
Cash and cash equivalents at end of period,"15,900.2","13,400.1"
""", encoding="utf-8")
    
    return extract_dir


def test_build_tables_index(sample_extract_dir: Path):
    tables_dir = sample_extract_dir / "tables"
    index = build_tables_index(tables_dir)
    
    assert len(index) == 3
    
    # Check P&L table
    pnl_tables = [t for t in index if "page_010" in t.filename]
    assert len(pnl_tables) == 1
    assert pnl_tables[0].statement_type == "pnl"
    assert pnl_tables[0].keywords_score >= 3

    cf_tables = [t for t in index if "page_020" in t.filename]
    assert len(cf_tables) == 1
    assert cf_tables[0].statement_type == "cash_flow"
    assert cf_tables[0].keywords_score >= 2


def test_build_financials(sample_extract_dir: Path):
    financials, ratios, tables_index = build_financials(sample_extract_dir, company="TestCo")
    
    # Check basic structure
    assert financials.company == "TestCo"
    assert financials.currency == "INR"
    assert len(financials.periods) >= 1
    
    # Check that we extracted some data
    assert len(financials.data) > 0
    
    # Check FY 2022 data
    fy2022_keys = [p for p in financials.periods if "2022" in p]
    if fy2022_keys:
        fy2022 = financials.data.get(fy2022_keys[0])
        if fy2022 and fy2022.revenue_from_operations:
            # Revenue should be around 168969.6
            assert fy2022.revenue_from_operations.value > 100000

        if fy2022 and fy2022.net_cash_from_operating:
            assert fy2022.net_cash_from_operating.value > 20000


def test_save_and_load_financials(sample_extract_dir: Path):
    financials, ratios, tables_index = build_financials(sample_extract_dir, company="TestCo")
    
    fin_path, ratios_path, idx_path = save_financials(
        sample_extract_dir, financials, ratios, tables_index
    )
    
    # Check files exist
    assert fin_path.exists()
    assert ratios_path.exists()
    assert idx_path.exists()
    
    # Load and verify
    loaded_fin = load_financials(sample_extract_dir)
    assert loaded_fin is not None
    assert loaded_fin["company"] == "TestCo"
    
    loaded_ratios = load_ratios(sample_extract_dir)
    assert loaded_ratios is not None


def test_compute_ratios(sample_extract_dir: Path):
    financials, ratios, _ = build_financials(sample_extract_dir, company="TestCo")
    
    # Check that ratios were computed
    assert len(ratios.periods) > 0
    
    # Net margin should be computed if we have PAT and Revenue
    if ratios.ratios.get("net_margin_pct"):
        for period, val in ratios.ratios["net_margin_pct"].items():
            if val is not None:
                # Net margin should be positive and reasonable (0-100%)
                assert 0 < val < 100


def test_financials_json_structure(sample_extract_dir: Path):
    """Test that financials.json has expected structure."""
    financials, ratios, tables_index = build_financials(sample_extract_dir, company="TestCo")
    save_financials(sample_extract_dir, financials, ratios, tables_index)
    
    loaded = load_financials(sample_extract_dir)
    
    # Check required top-level keys
    assert "company" in loaded
    assert "currency" in loaded
    assert "unit" in loaded
    assert "periods" in loaded
    assert "data" in loaded
    assert "warnings" in loaded
    
    # Check data structure
    for period, pdata in loaded["data"].items():
        assert "period" in pdata
        # Check that we have at least some fields
        field_keys = [
            "revenue_from_operations", "profit_after_tax",
            "total_assets", "total_equity"
        ]
        for key in field_keys:
            if pdata.get(key):
                assert "value" in pdata[key]
                assert "unit" in pdata[key]
                assert "confidence" in pdata[key]


# ============================================================================
# Edge Cases
# ============================================================================

def test_empty_tables_dir(tmp_path: Path):
    """Test handling of empty tables directory."""
    extract_dir = tmp_path / "empty"
    tables_dir = extract_dir / "tables"
    tables_dir.mkdir(parents=True)
    
    (extract_dir / "text.md").write_text("Empty", encoding="utf-8")
    
    financials, ratios, tables_index = build_financials(extract_dir)
    
    assert len(tables_index) == 0
    assert len(financials.periods) == 0
    assert "No financial periods" in str(financials.warnings)


def test_missing_tables_dir(tmp_path: Path):
    """Test handling of missing tables directory."""
    extract_dir = tmp_path / "notables"
    extract_dir.mkdir(parents=True)
    (extract_dir / "text.md").write_text("No tables", encoding="utf-8")
    
    financials, ratios, tables_index = build_financials(extract_dir)
    
    assert len(tables_index) == 0


def test_malformed_csv(tmp_path: Path):
    """Test handling of malformed CSV files."""
    extract_dir = tmp_path / "malformed"
    tables_dir = extract_dir / "tables"
    tables_dir.mkdir(parents=True)
    
    (extract_dir / "text.md").write_text("Test", encoding="utf-8")
    
    # Create malformed CSV
    bad_csv = tables_dir / "page_001_table_01.csv"
    bad_csv.write_text("This is not,,,valid\nCSV\"unclosed", encoding="utf-8")
    
    # Should not crash
    financials, ratios, tables_index = build_financials(extract_dir)
    assert financials is not None
