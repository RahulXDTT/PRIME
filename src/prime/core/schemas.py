"""Pydantic schemas for PRIME JSON I/O validation."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


# ============================================================================
# Financials Schemas
# ============================================================================


class ExtractedValueSchema(BaseModel):
    """Schema for a single extracted financial value with provenance."""
    value: Optional[float] = None
    raw_text: str = ""
    unit: str = "unit_not_specified"
    source_table: str = ""
    source_page: int = 0
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class PeriodDataSchema(BaseModel):
    """Schema for financial data of a single period."""
    period: str
    revenue_from_operations: Optional[ExtractedValueSchema] = None
    other_income: Optional[ExtractedValueSchema] = None
    total_income: Optional[ExtractedValueSchema] = None
    ebitda: Optional[ExtractedValueSchema] = None
    ebit: Optional[ExtractedValueSchema] = None
    finance_costs: Optional[ExtractedValueSchema] = None
    depreciation: Optional[ExtractedValueSchema] = None
    profit_before_tax: Optional[ExtractedValueSchema] = None
    tax_expense: Optional[ExtractedValueSchema] = None
    profit_after_tax: Optional[ExtractedValueSchema] = None
    total_assets: Optional[ExtractedValueSchema] = None
    total_equity: Optional[ExtractedValueSchema] = None
    total_borrowings: Optional[ExtractedValueSchema] = None
    current_assets: Optional[ExtractedValueSchema] = None
    current_liabilities: Optional[ExtractedValueSchema] = None
    net_cash_from_operating: Optional[ExtractedValueSchema] = None
    net_cash_from_investing: Optional[ExtractedValueSchema] = None
    net_cash_from_financing: Optional[ExtractedValueSchema] = None
    net_increase_cash: Optional[ExtractedValueSchema] = None
    cash_end_period: Optional[ExtractedValueSchema] = None


class FinancialsSchema(BaseModel):
    """Schema for the complete financials.json output."""
    company: str = "Unknown"
    currency: str = "INR"
    unit: str = "unit_not_specified"
    periods: List[str] = Field(default_factory=list)
    data: Dict[str, PeriodDataSchema] = Field(default_factory=dict)
    warnings: List[str] = Field(default_factory=list)

    @field_validator("warnings")
    @classmethod
    def limit_warnings(cls, v: List[str]) -> List[str]:
        return list(set(v))[:20]


# ============================================================================
# Ratios Schemas
# ============================================================================


class RatiosSchema(BaseModel):
    """Schema for ratios.json output."""
    periods: List[str] = Field(default_factory=list)
    ratios: Dict[str, Dict[str, Optional[float]]] = Field(default_factory=dict)


# ============================================================================
# Table Index Schema
# ============================================================================


class TableMetaSchema(BaseModel):
    """Schema for a single table metadata entry."""
    filename: str
    page: int = 0
    rows: int = 0
    cols: int = 0
    density: float = Field(default=0.0, ge=0.0, le=1.0)
    keywords_score: float = 0.0
    statement_type: str = ""
    is_consolidated: bool = False


# ============================================================================
# PDF Metadata Schema
# ============================================================================


class PdfMetaSchema(BaseModel):
    """Schema for meta.json output from PDF parsing."""
    input_pdf: str
    out_dir: str
    num_pages: int = 0
    num_tables: int = 0


# ============================================================================
# Validation helpers
# ============================================================================


def validate_financials(data: Dict[str, Any]) -> FinancialsSchema:
    """Validate a financials dict against the schema, raising on error."""
    return FinancialsSchema.model_validate(data)


def validate_ratios(data: Dict[str, Any]) -> RatiosSchema:
    """Validate a ratios dict against the schema, raising on error."""
    return RatiosSchema.model_validate(data)


def validate_table_index(data: List[Dict[str, Any]]) -> List[TableMetaSchema]:
    """Validate a list of table metadata dicts."""
    return [TableMetaSchema.model_validate(entry) for entry in data]
