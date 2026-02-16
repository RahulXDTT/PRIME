# tests/test_schemas.py
"""Tests for Pydantic schema validation."""
import pytest
from prime.core.schemas import (
    validate_financials,
    validate_ratios,
    validate_table_index,
    FinancialsSchema,
    RatiosSchema,
    ExtractedValueSchema,
)


def test_validate_minimal_financials():
    data = {
        "company": "TestCo",
        "currency": "INR",
        "unit": "₹ Cr",
        "periods": ["FY 2022"],
        "data": {
            "FY 2022": {
                "period": "FY 2022",
                "revenue_from_operations": {
                    "value": 1000.0,
                    "raw_text": "1,000",
                    "unit": "₹ Cr",
                    "source_table": "page_01.csv",
                    "source_page": 1,
                    "confidence": 0.9,
                },
            }
        },
        "warnings": [],
    }
    result = validate_financials(data)
    assert result.company == "TestCo"
    assert result.periods == ["FY 2022"]


def test_validate_empty_financials():
    data = {
        "company": "Unknown",
        "currency": "INR",
        "unit": "unit_not_specified",
        "periods": [],
        "data": {},
        "warnings": [],
    }
    result = validate_financials(data)
    assert result.periods == []


def test_validate_ratios():
    data = {
        "periods": ["FY 2022"],
        "ratios": {
            "roe_pct": {"FY 2022": 15.3},
            "roa_pct": {"FY 2022": None},
        },
    }
    result = validate_ratios(data)
    assert result.ratios["roe_pct"]["FY 2022"] == 15.3


def test_validate_table_index():
    data = [
        {
            "filename": "page_01.csv",
            "page": 1,
            "rows": 10,
            "cols": 3,
            "density": 0.85,
            "keywords_score": 5.0,
            "statement_type": "pnl",
        }
    ]
    result = validate_table_index(data)
    assert len(result) == 1
    assert result[0].statement_type == "pnl"


def test_confidence_bounds():
    with pytest.raises(Exception):
        ExtractedValueSchema(
            value=100, raw_text="100", unit="₹", confidence=1.5
        )
