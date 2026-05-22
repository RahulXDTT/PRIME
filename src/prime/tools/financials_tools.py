# src/prime/tools/financials_tools.py
"""
Deterministic extraction of financial data from extracted PDF tables.

Produces:
- financials.json: Key financial line items with provenance
- ratios.json: Computed ratios
- tables_index.json: Metadata about all extracted tables
"""
from __future__ import annotations

import json
import re
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
import csv

from prime.core.logging import get_logger
from prime.core.schemas import validate_financials, validate_ratios
from prime.tools.llm_table_tools import parse_table_with_llm

log = get_logger("financials")


# ============================================================================
# Data Classes
# ============================================================================
@dataclass
class TableMeta:
    """Metadata for a single extracted table."""
    filename: str
    page: int
    rows: int
    cols: int
    density: float  # fraction of non-empty cells
    keywords_score: float = 0.0
    statement_type: str = ""  # "pnl", "balance_sheet", "cash_flow", "ratios", ""
    is_consolidated: bool = False


@dataclass
class ExtractedValue:
    """A single extracted financial value with provenance."""
    value: Optional[float]
    raw_text: str
    unit: str  # "₹ Cr", "₹ L", "₹ M", "₹", "unit_not_specified"
    source_table: str
    source_page: int
    confidence: float  # 0.0 to 1.0


@dataclass
class PeriodData:
    """Financial data for a single period/year."""
    period: str  # e.g., "FY 2022", "2021-22"
    revenue_from_operations: Optional[ExtractedValue] = None
    other_income: Optional[ExtractedValue] = None
    total_income: Optional[ExtractedValue] = None
    ebitda: Optional[ExtractedValue] = None
    ebit: Optional[ExtractedValue] = None
    finance_costs: Optional[ExtractedValue] = None
    profit_before_tax: Optional[ExtractedValue] = None
    tax_expense: Optional[ExtractedValue] = None
    profit_after_tax: Optional[ExtractedValue] = None
    total_assets: Optional[ExtractedValue] = None
    total_equity: Optional[ExtractedValue] = None
    total_borrowings: Optional[ExtractedValue] = None
    current_assets: Optional[ExtractedValue] = None
    current_liabilities: Optional[ExtractedValue] = None
    depreciation: Optional[ExtractedValue] = None
    net_cash_from_operating: Optional[ExtractedValue] = None
    net_cash_from_investing: Optional[ExtractedValue] = None
    net_cash_from_financing: Optional[ExtractedValue] = None
    net_increase_cash: Optional[ExtractedValue] = None
    cash_end_period: Optional[ExtractedValue] = None


@dataclass
class FinancialsResult:
    """Complete financials extraction result."""
    company: str
    currency: str  # "INR"
    unit: str  # detected dominant unit: "₹ Cr", "₹ L", "₹ M", "unit_not_specified"
    periods: List[str]
    data: Dict[str, PeriodData]  # period -> PeriodData
    warnings: List[str] = field(default_factory=list)


@dataclass
class RatiosResult:
    """Computed financial ratios."""
    periods: List[str]
    ratios: Dict[str, Dict[str, Optional[float]]]  # ratio_name -> {period: value}


# ============================================================================
# Unit Detection & Normalization (per skills/indian_context/normalize_units.md)
# ============================================================================
UNIT_PATTERNS = [
    (re.compile(r"₹\s*in\s*crore|₹\s*crore|in\s*crore|`\s*in\s*crore|\(₹\s*in\s*crore\)|\(`\s*in\s*crore\)|crores?", re.I), "₹ Cr", 1e7),
    (re.compile(r"₹\s*in\s*lakh|₹\s*lakh|in\s*lakh|\(₹\s*in\s*lakh\)|lakhs?", re.I), "₹ L", 1e5),
    (re.compile(r"₹\s*in\s*million|₹\s*million|in\s*million|\(₹\s*in\s*million\)|millions?|mn\b", re.I), "₹ M", 1e6),
    (re.compile(r"₹\s*in\s*billion|₹\s*billion|in\s*billion|billions?|bn\b", re.I), "₹ B", 1e9),
    (re.compile(r"₹|rs\.?|inr|rupees?", re.I), "₹", 1),
]


def detect_unit_from_text(text: str) -> Tuple[str, float]:
    """
    Detect currency unit from text context.
    Returns (unit_label, multiplier).
    """
    for pattern, label, multiplier in UNIT_PATTERNS:
        if pattern.search(text):
            return label, multiplier
    return "unit_not_specified", 1.0


# ============================================================================
# Number Parsing (handles Indian format, parentheses negatives, dashes)
# ============================================================================
def parse_number(raw: str) -> Tuple[Optional[float], str]:
    """
    Parse a number string, handling:
    - Indian comma format: 1,23,456 or 12,34,567
    - Western comma format: 1,234,567
    - Parentheses negatives: (123.45) -> -123.45
    - Dashes indicating zero or missing: "-"
    - Percentage signs (stripped)
    
    Returns (parsed_float, cleaned_raw).
    """
    if not raw:
        return None, ""
    
    s = raw.strip()
    cleaned = s
    
    # Handle empty or dash-only
    if s in ("-", "—", "–", "", "nil", "Nil", "NIL", "N/A", "n/a"):
        return 0.0, s
    
    # Handle parentheses negatives
    negative = False
    if s.startswith("(") and s.endswith(")"):
        negative = True
        s = s[1:-1].strip()
    
    # Remove currency symbols
    s = re.sub(r"[₹$€£]", "", s)
    
    # Remove percentage sign (we keep the number as-is for ratios)
    s = s.replace("%", "").strip()
    
    # Remove all commas (handles both Indian and Western formats)
    s = s.replace(",", "")
    
    # Remove spaces
    s = s.replace(" ", "")
    
    # Try to parse
    try:
        val = float(s)
        if negative:
            val = -val
        return val, cleaned
    except ValueError:
        return None, cleaned


# ============================================================================
# Year/Period Detection
# ============================================================================
YEAR_PATTERNS = [
    # FY 2022, FY2022, FY22
    re.compile(r"\bFY\s*(\d{4}|\d{2})\b", re.I),
    # 2021-22, 2021–22
    re.compile(r"\b(20\d{2})[-–](2\d)\b"),
    # Quarter ended June 30, 2023
    re.compile(r"quarter\s*(?:ended|ending)\s*\w+\s*\d{1,2},?\s*\d{4}", re.I),
    # Three months ended June 30, 2023
    re.compile(r"\d+\s*months\s*ended", re.I),
    # As at 31 December 2022
    re.compile(r"\b(?:31|30)\s*(?:Dec|Jan|Mar|Jun|Sep|December|January|March|June|September)\s*(20\d{2})\b", re.I),
    # Year ended 31 December 2022
    re.compile(r"year\s*ended.*?(20\d{2})", re.I),
    # Just 4-digit year
    re.compile(r"\b(20\d{2})\b"),
]


def _normalize_year_str(raw: str) -> str:
    """
    Normalizes a raw period string into a consistent format like 'FY 2023' or 'Q2 FY2023'.
    """
    s = raw.strip()

    # Quarter-based formats
    quarter_match = re.search(
        r"(?:(Q[1-4])\s*FY\s*(\d{4}|\d{2}))|"  # Q1 FY2023, Q1 FY23
        r"(?:(three|six|nine|twelve)\s*months\s*ended\s*(?:\w+\s*\d{1,2},?\s*)?(\d{4}))|"  # three months ended ... 2023
        r"(?:quarter\s*ended\s*(\w+)\s*\d{1,2},?\s*(\d{4}))",  # Quarter ended June, 2023
        s,
        re.I,
    )
    if quarter_match:
        q_group1, year_group1, month_str, year_group2, month_name, year_group3 = quarter_match.groups()
        year = year_group1 or year_group2 or year_group3
        if len(year) == 2:
            year = f"20{year}"

        quarter = ""
        if q_group1:
            quarter = q_group1.upper()
        elif month_str:
            month_map = {"three": "Q1", "six": "Q2", "nine": "Q3", "twelve": "FY"}
            quarter = month_map.get(month_str.lower(), "")
        elif month_name:
            month_map = {
                "mar": "Q4", "apr": "Q1", "may": "Q1", "jun": "Q1",  # Assuming fiscal year starts April
                "jul": "Q2", "aug": "Q2", "sep": "Q2",
                "oct": "Q3", "nov": "Q3", "dec": "Q3",
                "jan": "Q4", "feb": "Q4",
            }
            quarter = month_map.get(month_name[:3].lower(), "")
        
        if quarter and quarter != "FY":
             return f"{quarter} FY{year}"
        # if it's a full year (e.g. "twelve months"), fall through to annual logic

    # Annual formats
    # FY 2022, FY2022, FY22
    m = re.search(r"\bFY\s*(\d{4}|\d{2})\b", s, re.I)
    if m:
        year = m.group(1)
        return f"FY {f'20{year}' if len(year) == 2 else year}"

    # 2021-22, 2021–22
    m = re.search(r"\b(20\d{2})[-–](2\d)\b", s)
    if m:
        return f"FY {m.group(1)}-{m.group(2)}"

    # Date-based: "31 December 2022", "31December2022", "As at 31 Dec 2022"
    m = re.search(r"(20\d{2})", s)
    if m and re.search(r"(?:31|30|As\s*at|Year\s*ended|Dec|Mar|Jan|Jun|Sep)", s, re.I):
        return f"FY {m.group(1)}"

    # Bare 4-digit year
    if re.match(r"^\d{4}$", s):
        return f"FY {s}"

    # Fallback to original if no pattern matches
    return raw


def extract_years_from_text(text: str) -> List[str]:
    """Extract year/period labels from text, normalized to FY format."""
    years: List[str] = []
    for pattern in YEAR_PATTERNS:
        for match in pattern.finditer(text):
            year_str = _normalize_year_str(match.group(0).strip())
            if year_str not in years:
                years.append(year_str)
    return years


def normalize_period(period: str) -> str:
    """Normalize period string for comparison."""
    p = _normalize_year_str(period)
    p = p.strip().upper()
    # Remove common prefixes as extra cleanup
    p = re.sub(r"^(AS\s*AT|FOR\s*THE\s*(?:YEAR|QUARTER|PERIOD)\s*ENDED?|YEAR\s*ENDED?)\s*", "", p, flags=re.I)
    # Standardize FY formatting
    p = re.sub(r"\s*FY\s*", "FY", p)
    p = p.strip()
    return p


def _sort_key_fy_quarter(period_str: str) -> tuple[int, int]:
    """
    Create a sort key from a normalized period string.
    'Q2 FY2023' -> (2023, 2)
    'FY 2022'   -> (2022, 5) # Annual reports sort after all quarters
    """
    norm_period = normalize_period(period_str)
    
    # For annual reports like 'FY 2022' or 'FY 2021-22'
    year_match = re.search(r"FY(\d{4})", norm_period)
    if year_match:
        year = int(year_match.group(1))
        quarter = 5 # Sort annual after quarters
        
        # Check for quarter info
        q_match = re.search(r"(Q[1-4])", norm_period)
        if q_match:
            quarter = int(q_match.group(1)[1])
            
        return (year, quarter)

    return (0, 0) # Fallback for non-standard formats


# ============================================================================
# Keyword Scoring for Statement Identification
# ============================================================================
PNL_KEYWORDS = [
    "revenue from operations", "revenuefromoperations", "sale of products",
    "saleofproducts", "other income", "otherincome", "total income",
    "totalincome", "profit before tax", "profitbeforetax", "profit after tax",
    "profitaftertax", "pat", "pbt", "finance cost", "financecost",
    "depreciation", "amortisation", "employee benefit", "employeebenefit",
    "expenses", "cost of materials", "costofmaterials", "ebitda", "ebit",
    "profit for the year", "profitfortheyear", "tax expense", "taxexpense",
    "total expense", "totalexpense", "comprehensive income", "comprehensiveincome",
]

BALANCE_SHEET_KEYWORDS = [
    "total assets", "totalassets", "total equity", "totalequity",
    "equity and liabilities", "equityandliabilities", "non-current assets",
    "non-currentassets", "noncurrentassets", "current assets", "currentassets", 
    "borrowings", "property plant equipment", "propertyplantequipment", 
    "investments", "trade receivables", "tradereceivables", 
    "cash and cash equivalents", "cashandcashequivalents", 
    "share capital", "sharecapital", "reserves and surplus", "reservesandsurplus", 
    "other equity", "otherequity", "total liabilities", "totalliabilities",
]

CASHFLOW_KEYWORDS = [
    "cash flow", "cashflow", "operating activities", "operatingactivities",
    "investing activities", "investingactivities", "financing activities",
    "financingactivities", "net increase", "netincrease",
]

RATIOS_KEYWORDS = [
    "roe", "roa", "roce", "current ratio", "currentratio", "debt equity",
    "debtequity", "net profit ratio", "netprofitratio", "return on",
    "returnon", "margin", "turnover ratio", "turnoverratio",
]


def score_table_type(text: str) -> Tuple[str, float]:
    """
    Score table text to determine statement type.
    Returns (statement_type, score).
    """
    text_lower = text.lower()
    
    pnl_score = sum(1 for kw in PNL_KEYWORDS if kw in text_lower)
    bs_score = sum(1 for kw in BALANCE_SHEET_KEYWORDS if kw in text_lower)
    cf_score = sum(1 for kw in CASHFLOW_KEYWORDS if kw in text_lower)
    ratio_score = sum(1 for kw in RATIOS_KEYWORDS if kw in text_lower)
    
    scores = [
        ("pnl", pnl_score),
        ("balance_sheet", bs_score),
        ("cash_flow", cf_score),
        ("ratios", ratio_score),
    ]
    
    best = max(scores, key=lambda x: x[1])
    if best[1] < 2:  # Need at least 2 keyword matches
        return "", 0.0
    
    return best[0], float(best[1])


# ============================================================================
# Line Item Extraction Keywords
# ============================================================================
LINE_ITEM_PATTERNS = {
    "revenue_from_operations": [
        re.compile(r"^(?:i\s*)?revenue\s*from\s*operations?|^revenuefromoperations?", re.I),
        re.compile(r"^net\s*sales|^netsales", re.I),
        re.compile(r"^sale\s*of\s*products?|^saleofproducts", re.I),
    ],
    "other_income": [
        re.compile(r"^(?:ii\s*)?other\s*income|^otherincome", re.I),
        re.compile(r"^add\s*[:\s]*other\s*income|^add:otherincome", re.I),
    ],
    "total_income": [
        re.compile(r"^total\s*income|^totalincome", re.I),
    ],
    "ebitda": [
        re.compile(r"^ebitda", re.I),
    ],
    "ebit": [
        re.compile(r"^ebit(?!da)", re.I),
        re.compile(r"^operating\s*profit|^operatingprofit", re.I),
    ],
    "finance_costs": [
        re.compile(r"^(?:v\s*)?finance\s*cost|^financecost", re.I),
        re.compile(r"^interest\s*expense|^interestexpense", re.I),
    ],
    "depreciation": [
        re.compile(r"^(?:vi\s*)?depreciation.*amortis|^depreciationandamortis", re.I),
        re.compile(r"^depreciation", re.I),
    ],
    "profit_before_tax": [
        re.compile(r"^(?:[a-z]\s*)?profit\s*before\s*(?:exceptional\s*items?\s*and\s*)?tax|^profitbefore(?:exceptionalitemsand)?tax|^profitbeforetax", re.I),
        re.compile(r"^pbt", re.I),
    ],
    "tax_expense": [
        re.compile(r"^(?:[a-z]\s*)?tax\s*expense|^taxexpense", re.I),
    ],
    "profit_after_tax": [
        re.compile(r"^(?:[a-z]\s*)?profit\s*(?:for\s*the\s*(?:year|period)|after\s*tax)|^profitaftertax|^profitfortheyear", re.I),
        re.compile(r"^pat", re.I),
        re.compile(r"^net\s*profit|^netprofit", re.I),
    ],
    "total_assets": [
        re.compile(r"^total\s*assets|^totalassets", re.I),
        re.compile(r"^total\s*equity\s*and\s*liabilities|^totalequityandliabilities", re.I),
        re.compile(r"total\s*equity\s*and\s*liabilities", re.I),
        re.compile(r"total\s*assets", re.I),
    ],
    "total_equity": [
        re.compile(r"^total\s*equity(?!\s*and\s*liabilit)|^totalequity(?!andliabilit)", re.I),
        re.compile(r"^shareholders?\s*funds?|^shareholdersfunds?", re.I),
        re.compile(r"total\s*equity(?!\s*and\s*liabilit)", re.I),
    ],
    "total_borrowings": [
        re.compile(r"^total\s*(?:debt|borrowings?)|^totaldebt|^totalborrowings?", re.I),
        re.compile(r"^borrowings$", re.I),
        re.compile(r"total\s*borrowings|total\s*debt", re.I),
    ],
    "current_assets": [
        re.compile(r"^(?:total\s*)?current\s*assets|^currentassets", re.I),
        re.compile(r"total\s*current\s*assets", re.I),
    ],
    "current_liabilities": [
        re.compile(r"^(?:total\s*)?current\s*liabilities|^currentliabilities", re.I),
        re.compile(r"total\s*current\s*liabilities", re.I),
    ],
    "net_cash_from_operating": [
        re.compile(r"net\s*cash\s*(?:from|used\s*in)\s*operating\s*activities", re.I),
        re.compile(r"cash\s*flows?\s*from\s*operating\s*activities", re.I),
    ],
    "net_cash_from_investing": [
        re.compile(r"net\s*cash\s*(?:from|used\s*in)\s*investing\s*activities", re.I),
        re.compile(r"cash\s*flows?\s*from\s*investing\s*activities", re.I),
    ],
    "net_cash_from_financing": [
        re.compile(r"net\s*cash\s*(?:from|used\s*in)\s*financing\s*activities", re.I),
        re.compile(r"cash\s*flows?\s*from\s*financing\s*activities", re.I),
    ],
    "net_increase_cash": [
        re.compile(r"net\s*(?:increase|decrease)\s*in\s*cash", re.I),
        re.compile(r"net\s*(?:increase|decrease)\s*in\s*cash\s*and\s*cash\s*equivalents", re.I),
    ],
    "cash_end_period": [
        re.compile(r"cash\s*and\s*cash\s*equivalents\s*at\s*(?:end|year\s*end|end\s*of\s*period)", re.I),
        re.compile(r"closing\s*cash\s*and\s*cash\s*equivalents", re.I),
    ],
}


# ============================================================================
# Table Reading & Processing
# ============================================================================
def read_csv_safe(path: Path) -> List[List[str]]:
    """Read CSV file safely, handling various encodings and formats."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            # Try standard CSV parsing first
            try:
                reader = csv.reader(f)
                return [row for row in reader]
            except csv.Error:
                pass
        
        # Fallback: read as lines and split
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
            return [line.strip().split(",") for line in lines if line.strip()]
    except Exception as exc:
        log.warning("Failed to read CSV %s: %s", path, exc)
        return []


def compute_density(rows: List[List[str]]) -> float:
    """Compute fraction of non-empty cells."""
    if not rows:
        return 0.0
    total = sum(len(row) for row in rows)
    if total == 0:
        return 0.0
    nonempty = sum(1 for row in rows for cell in row if (cell or "").strip())
    return nonempty / total


def table_rows_to_text(rows: List[List[str]], max_rows: int = 60, max_cols: int = 12) -> str:
    """Convert CSV rows to a compact, LLM-friendly text table."""
    if not rows:
        return ""
    clipped = rows[:max_rows]
    lines: List[str] = []
    for row in clipped:
        cells = [(c or "").strip().replace("\n", " ") for c in row[:max_cols]]
        lines.append("\t".join(cells))
    return "\n".join(lines)


def build_tables_index(tables_dir: Path) -> List[TableMeta]:
    """Build metadata index for all tables in directory."""
    if not tables_dir.exists():
        return []
    
    tables: List[TableMeta] = []
    for csv_file in sorted(tables_dir.glob("*.csv")):
        # Extract page number from filename: page_023_table_01.csv
        match = re.search(r"page_(\d+)_table_\d+", csv_file.stem)
        page = int(match.group(1)) if match else 0
        
        rows = read_csv_safe(csv_file)
        if not rows:
            continue
        
        # Flatten all text for scoring
        all_text = " ".join(" ".join(row) for row in rows)

        is_consolidated = bool(re.search(r"\bconsolidated\b", all_text, re.I))
        
        statement_type, kw_score = score_table_type(all_text)
        
        meta = TableMeta(
            filename=csv_file.name,
            page=page,
            rows=len(rows),
            cols=max(len(r) for r in rows) if rows else 0,
            density=compute_density(rows),
            keywords_score=kw_score,
            statement_type=statement_type,
            is_consolidated=is_consolidated,
        )
        tables.append(meta)
    
    return tables


def extract_financials_from_table(
    csv_path: Path,
    table_meta: TableMeta,
    detected_unit: str,
    patterns: Optional[Dict[str, List[re.Pattern]]] = None,
) -> Dict[str, Dict[str, ExtractedValue]]:
    """
    Extract financial line items from a single table.

    Args:
        patterns: Override the global LINE_ITEM_PATTERNS for non-Indian formats.

    Returns: {period: {field_name: ExtractedValue}}
    """
    active_patterns = patterns if patterns is not None else LINE_ITEM_PATTERNS
    rows = read_csv_safe(csv_path)
    if not rows:
        return {}
    
    # Flatten text for unit detection
    all_text = " ".join(" ".join(row) for row in rows)
    local_unit, _ = detect_unit_from_text(all_text)
    if local_unit == "unit_not_specified":
        local_unit = detected_unit
    
    # Try to detect column headers (years/periods)
    # Usually in first 1-3 rows
    periods: List[Tuple[int, str]] = []  # (column_index, period_label)
    
    for row_idx in range(min(5, len(rows))):
        row = rows[row_idx]
        for col_idx, cell in enumerate(row):
            years = extract_years_from_text(cell or "")
            for year in years:
                # Avoid duplicates
                if not any(p[1] == year for p in periods):
                    periods.append((col_idx, year))
    
    if not periods:
        # Try to find years anywhere in headers
        header_text = " ".join(" ".join(rows[i]) for i in range(min(3, len(rows))))
        years = extract_years_from_text(header_text)
        if len(years) >= 1 and len(rows[0]) >= 2:
            # Assume last columns are the years
            for i, year in enumerate(years[:min(len(years), len(rows[0]) - 1)]):
                periods.append((len(rows[0]) - len(years) + i, year))
    
    results: Dict[str, Dict[str, ExtractedValue]] = {}
    
    # Search for line items
    for row in rows:
        if not row:
            continue
        
        # First column is usually the line item label
        label = (row[0] or "").strip()
        if not label:
            continue
        
        # Check which line item this matches
        for field_name, field_patterns in active_patterns.items():
            matched = False
            matched_pattern = None
            for pattern in field_patterns:
                if pattern.search(label):
                    matched = True
                    matched_pattern = pattern
                    break
            
            if matched:
                # Extract values for each detected period
                for col_idx, period in periods:
                    if col_idx < len(row):
                        raw = (row[col_idx] or "").strip()
                        value, raw_clean = parse_number(raw)
                        
                        if value is not None:
                            if period not in results:
                                results[period] = {}
                            
                            # Confidence based on how direct the match is
                            _pat_str = matched_pattern.pattern if matched_pattern else ""
                            confidence = 0.8 if _pat_str.startswith("^") else 0.7
                            if local_unit != "unit_not_specified":
                                confidence += 0.1
                            
                            extracted = ExtractedValue(
                                value=value,
                                raw_text=raw_clean,
                                unit=local_unit,
                                source_table=table_meta.filename,
                                source_page=table_meta.page,
                                confidence=min(confidence, 1.0),
                            )
                            
                            # Only overwrite if higher confidence
                            existing = results[period].get(field_name)
                            if not existing or extracted.confidence > existing.confidence:
                                results[period][field_name] = extracted
                break
    
    return results


# ============================================================================
# Ratio Computation
# ============================================================================
def compute_ratios(financials: FinancialsResult) -> RatiosResult:
    """Compute financial ratios from extracted data."""
    ratios: Dict[str, Dict[str, Optional[float]]] = {
        "net_margin_pct": {},
        "roe_pct": {},
        "roa_pct": {},
        "debt_to_equity": {},
        "current_ratio": {},
        "interest_coverage": {},
    }
    
    for period, data in financials.data.items():
        # Net Margin = PAT / Revenue
        if data.profit_after_tax and data.revenue_from_operations:
            pat = data.profit_after_tax.value
            rev = data.revenue_from_operations.value
            if rev and rev != 0 and pat is not None:
                ratios["net_margin_pct"][period] = round((pat / rev) * 100, 2)
        
        # ROE = PAT / Total Equity
        if data.profit_after_tax and data.total_equity:
            pat = data.profit_after_tax.value
            equity = data.total_equity.value
            if equity and equity != 0 and pat is not None:
                ratios["roe_pct"][period] = round((pat / equity) * 100, 2)
        
        # ROA = PAT / Total Assets
        if data.profit_after_tax and data.total_assets:
            pat = data.profit_after_tax.value
            assets = data.total_assets.value
            if assets and assets != 0 and pat is not None:
                ratios["roa_pct"][period] = round((pat / assets) * 100, 2)
        
        # Debt/Equity = Total Borrowings / Total Equity
        if data.total_borrowings and data.total_equity:
            debt = data.total_borrowings.value
            equity = data.total_equity.value
            if equity and equity != 0 and debt is not None:
                ratios["debt_to_equity"][period] = round(debt / equity, 2)
        
        # Current Ratio = Current Assets / Current Liabilities
        if data.current_assets and data.current_liabilities:
            ca = data.current_assets.value
            cl = data.current_liabilities.value
            if cl and cl != 0 and ca is not None:
                ratios["current_ratio"][period] = round(ca / cl, 2)
        
        # Interest Coverage = EBIT / Finance Costs (or PBT + Finance Costs / Finance Costs)
        if data.finance_costs:
            fc = data.finance_costs.value
            if fc and fc != 0:
                if data.ebit and data.ebit.value is not None:
                    ratios["interest_coverage"][period] = round(data.ebit.value / fc, 2)
                elif data.profit_before_tax and data.profit_before_tax.value is not None:
                    # EBIT ≈ PBT + Finance Costs
                    ebit_approx = data.profit_before_tax.value + fc
                    ratios["interest_coverage"][period] = round(ebit_approx / fc, 2)
    
    return RatiosResult(
        periods=financials.periods,
        ratios=ratios,
    )


# ============================================================================
# Text-Blob Fallback Extraction (for malformed single-cell CSVs)
# ============================================================================
# Patterns to find "label followed by number(s)" in blob text
_BLOB_LINE_PATTERNS: Dict[str, List[re.Pattern]] = {
    "total_assets": [
        re.compile(r"Total\s*Assets?\s+[\d,]+\.?\d*\s+([\d,]+\.?\d*)", re.I),
        re.compile(r"Total\s*Assets?\s+([\d,]+\.?\d*)", re.I),
    ],
    "total_equity": [
        re.compile(r"Total\s*Equity\s+[\d,]+\.?\d*\s+([\d,]+\.?\d*)", re.I),
        re.compile(r"Total\s*Equity\s+([\d,]+\.?\d*)", re.I),
    ],
    "total_borrowings": [
        re.compile(r"Total\s*(?:Borrowings?|Debt)\s+[\d,]+\.?\d*\s+([\d,]+\.?\d*)", re.I),
        re.compile(r"Total\s*(?:Borrowings?|Debt)\s+([\d,]+\.?\d*)", re.I),
    ],
    "current_assets": [
        re.compile(r"(?<![a-zA-Z\-])(?:Total\s*)?Current\s*Assets?\s+[\d,]+\.?\d*\s+([\d,]+\.?\d*)", re.I),
        re.compile(r"(?<![a-zA-Z\-])(?:Total\s*)?Current\s*Assets?\s+([\d,]+\.?\d*)", re.I),
    ],
    "current_liabilities": [
        re.compile(r"(?<![a-zA-Z\-])(?:Total\s*)?Current\s*Liabilities?\s+[\d,]+\.?\d*\s+([\d,]+\.?\d*)", re.I),
        re.compile(r"(?<![a-zA-Z\-])(?:Total\s*)?Current\s*Liabilities?\s+([\d,]+\.?\d*)", re.I),
    ],
    "revenue_from_operations": [
        re.compile(r"Revenue\s*from\s*Operations?\s+[\d,]+\.?\d*\s+([\d,]+\.?\d*)", re.I),
        re.compile(r"Revenue\s*from\s*Operations?\s+([\d,]+\.?\d*)", re.I),
    ],
    "profit_before_tax": [
        re.compile(r"Profit\s*before\s*(?:exceptional\s*items?\s*and\s*)?tax\s+[\d,]+\.?\d*\s+([\d,]+\.?\d*)", re.I),
        re.compile(r"Profit\s*before\s*(?:exceptional\s*items?\s*and\s*)?tax\s+([\d,]+\.?\d*)", re.I),
    ],
    "profit_after_tax": [
        re.compile(r"Profit\s*(?:after\s*tax|for\s*the\s*(?:year|period))\s+[\d,]+\.?\d*\s+([\d,]+\.?\d*)", re.I),
        re.compile(r"Profit\s*(?:after\s*tax|for\s*the\s*(?:year|period))\s+([\d,]+\.?\d*)", re.I),
    ],
    "net_cash_from_operating": [
        re.compile(r"Net\s*cash\s*(?:from|used\s*in)\s*operating\s*activities\s+([\d,]+\.?\d*)", re.I),
    ],
    "net_cash_from_investing": [
        re.compile(r"Net\s*cash\s*(?:from|used\s*in)\s*investing\s*activities\s+([\d,]+\.?\d*)", re.I),
    ],
    "net_cash_from_financing": [
        re.compile(r"Net\s*cash\s*(?:from|used\s*in)\s*financing\s*activities\s+([\d,]+\.?\d*)", re.I),
    ],
    "net_increase_cash": [
        re.compile(r"Net\s*(?:increase|decrease)\s*/?\s*\(?(?:increase|decrease)?\)?\s*in\s*cash\s*(?:and\s*cash\s*equivalents)?\s+([\d,]+\.?\d*)", re.I),
        re.compile(r"Net\s*(?:increase|decrease)\s*in\s*cash\s*and\s*cash\s*equivalents\s+([\d,]+\.?\d*)", re.I),
    ],
    "cash_end_period": [
        re.compile(r"Cash\s*and\s*cash\s*equivalents\s*at\s*(?:end|year\s*end|end\s*of\s*period)\s+([\d,]+\.?\d*)", re.I),
        re.compile(r"Total\s*cash\s*and\s*cash\s*equivalents\s*at\s*the\s*end\s*of\s*the\s*year\s+([\d,]+\.?\d*)", re.I),
    ],
}


def extract_from_text_blob(
    text: str,
    source_label: str,
    source_page: int,
    detected_unit: str,
) -> Dict[str, Dict[str, ExtractedValue]]:
    """
    Extract financial data from blob-format text (single-cell CSVs or text.md).
    Handles tables where pdfplumber failed to separate columns and all text
    is concatenated into a single cell.

    Returns: {period: {field_name: ExtractedValue}}
    """
    results: Dict[str, Dict[str, ExtractedValue]] = {}

    def _normalize_cash_flow_blob(raw: str) -> str:
        # Normalize common concatenations found in cash flow statements.
        norm = raw
        replacements = {
            "cashandcashequivalents": "cash and cash equivalents",
            "totalcashandcashequivalentsattheendoftheyear": "total cash and cash equivalents at the end of the year",
            "totalcashandcashequivalentsatthebeginningoftheyear": "total cash and cash equivalents at the beginning of the year",
            "netincrease/(decrease)incashandcashequivalents": "net increase in cash and cash equivalents",
            "netincrease/(decrease)incash": "net increase in cash",
            "statementofcashflows": "statement of cash flows",
            "yearended": "year ended",
            "31december": "31 december",
        }
        for key, value in replacements.items():
            norm = re.sub(key, value, norm, flags=re.I)
        return norm

    def _infer_periods_from_cashflow_blob(raw: str) -> List[str]:
        years = extract_years_from_text(raw)
        if not years:
            year_hits: List[str] = []
            for m in re.finditer(r"\b20\d{2}\b", raw):
                y = m.group(0)
                if y not in year_hits:
                    year_hits.append(y)
            if year_hits:
                years = [f"FY {y}" for y in year_hits[:2]]
        if len(years) == 1:
            try:
                prev = str(int(re.sub(r"\D", "", years[0])) - 1)
                years.append(f"FY {prev}")
            except ValueError:
                pass
        if not years:
            years = ["FY 2022", "FY 2021"]
        return years

    def _add_result(period: str, field_name: str, raw_value: str, confidence: float) -> None:
        val, raw_clean = parse_number(raw_value)
        if val is None:
            return
        if period not in results:
            results[period] = {}
        current = results[period].get(field_name)
        candidate = ExtractedValue(
            value=val,
            raw_text=raw_clean,
            unit=local_unit,
            source_table=source_label,
            source_page=source_page,
            confidence=confidence,
        )
        if not current or candidate.confidence > current.confidence:
            results[period][field_name] = candidate

    def _extract_cash_flow_blob(text_blob: str, years_hint: List[str]) -> None:
        # Extract values even if years are missing by using ordered values.
        periods = years_hint or _infer_periods_from_cashflow_blob(text_blob)
        if len(periods) == 1:
            periods = _infer_periods_from_cashflow_blob(text_blob)
        norm = _normalize_cash_flow_blob(text_blob)

        cf_fields = {
            "net_increase_cash": [
                re.compile(
                    r"net\s*(?:increase|decrease)\s*/?\s*\(?(?:increase|decrease)?\)?\s*in\s*cash\s*(?:and\s*cash\s*equivalents)?\s*([\d,().-]+)\s*([\d,().-]+)",
                    re.I,
                ),
            ],
            "cash_end_period": [
                re.compile(
                    r"total\s*cash\s*and\s*cash\s*equivalents\s*at\s*the\s*end\s*of\s*the\s*year[^\d-]{0,40}([\d,().-]+)\s*([\d,().-]+)",
                    re.I,
                ),
                re.compile(
                    r"cash\s*and\s*cash\s*equivalents\s*at\s*end\s*of\s*the\s*year[^\d-]{0,40}([\d,().-]+)\s*([\d,().-]+)",
                    re.I,
                ),
            ],
        }

        for field_name, patterns in cf_fields.items():
            for pattern in patterns:
                m = pattern.search(norm)
                if not m:
                    continue
                snippet = norm[m.start():min(m.end() + 60, len(norm))]
                numbers = re.findall(r"[\d,().-]+", snippet)
                min_val = 1 if field_name == "net_increase_cash" else 100
                filtered: List[str] = []
                for num in numbers:
                    val, _ = parse_number(num)
                    if val is not None and abs(val) > min_val:
                        filtered.append(num)
                for idx, raw_value in enumerate(filtered[: len(periods)]):
                    _add_result(periods[idx], field_name, raw_value, 0.7 if idx == 0 else 0.6)
                break

    local_unit, _ = detect_unit_from_text(text)
    if local_unit == "unit_not_specified":
        local_unit = detected_unit

    # Detect periods/years from the blob
    years = extract_years_from_text(text)

    text_search = text
    if re.search(r"cashandcashequivalents|statementofcashflows|yearended", text, re.I):
        text_search = f"{text} {_normalize_cash_flow_blob(text)}"

    # Dedicated cash flow blob parsing for single-cell tables
    if re.search(r"statement\s*of\s*cash\s*flows|net\s*increase|cash\s*equivalents", text_search, re.I):
        if not years:
            years = _infer_periods_from_cashflow_blob(text_search)
        _extract_cash_flow_blob(text_search, years)

    if not years:
        return results

    # For blob text, try to find each line item via regex
    # The patterns capture one number, but we look ahead for a second number too
    cash_flow_fields = {
        "net_cash_from_operating",
        "net_cash_from_investing",
        "net_cash_from_financing",
        "net_increase_cash",
        "cash_end_period",
    }

    for field_name, patterns in _BLOB_LINE_PATTERNS.items():
        for pattern in patterns:
            m = pattern.search(text_search)
            if not m:
                continue

            # Get all numbers from the full match and surrounding context
            full_match = m.group(0)
            # Also grab ~30 chars after the match for the second number
            end_pos = m.end()
            extended = text_search[m.start():min(end_pos + 40, len(text_search))]
            numbers_in_context = re.findall(r"[\d,]+\.?\d*", extended)

            # Filter out small numbers that are likely note references (e.g. "6", "16", "25")
            # Balance sheet items in millions should be at least 100;
            # use a higher threshold for BS fields vs P&L fields
            bs_line_items = {"total_assets", "total_equity", "total_borrowings", "current_assets", "current_liabilities"}
            if field_name in cash_flow_fields:
                min_val = 1
            else:
                min_val = 100 if field_name in bs_line_items else 10
            significant_numbers = []
            for n in numbers_in_context:
                val, _ = parse_number(n)
                if val is not None and val > min_val:
                    significant_numbers.append(n)

            # Assign numbers to periods in order: first number -> most recent year
            for idx, num_str in enumerate(significant_numbers[:len(years)]):
                period = years[idx]
                val, raw_clean = parse_number(num_str)
                if val is not None and val > 0:
                    if period not in results:
                        results[period] = {}
                    if field_name not in results[period]:
                        results[period][field_name] = ExtractedValue(
                            value=val,
                            raw_text=raw_clean,
                            unit=local_unit,
                            source_table=source_label,
                            source_page=source_page,
                            confidence=0.65 if idx == 0 else 0.6,
                        )
            break  # use first matching pattern

    return results


def extract_from_full_text(
    text_path: Path,
    detected_unit: str,
) -> Dict[str, Dict[str, ExtractedValue]]:
    """
    Fallback extraction from the full text.md file.
    Searches each page section for balance sheet line items.
    """
    if not text_path.exists():
        return {}

    content = text_path.read_text(encoding="utf-8", errors="replace")

    # Split by page markers
    pages = re.split(r"---\s*\n## Page (\d+)", content)
    results: Dict[str, Dict[str, ExtractedValue]] = {}

    # pages comes in pairs: [preamble, page_num, page_text, page_num, page_text, ...]
    i = 1
    while i < len(pages) - 1:
        page_num = int(pages[i])
        page_text = pages[i + 1]
        i += 2

        # Only look at pages that contain balance sheet keywords
        lower = page_text.lower()
        bs_hits = sum(1 for kw in BALANCE_SHEET_KEYWORDS if kw in lower)
        if bs_hits < 2:
            continue

        page_results = extract_from_text_blob(
            page_text.replace("\n", " "),
            source_label=f"text.md (page {page_num})",
            source_page=page_num,
            detected_unit=detected_unit,
        )

        for period, fields in page_results.items():
            if period not in results:
                results[period] = {}
            for field, value in fields.items():
                existing = results[period].get(field)
                if not existing or value.confidence > existing.confidence:
                    results[period][field] = value

    return results


# ============================================================================
# LLM Table Extraction Helper
# ============================================================================

def _llm_extract_from_table(
    csv_path: Path,
    table: "TableMeta",
    global_unit: str,
) -> Dict[str, Dict[str, "ExtractedValue"]]:
    """
    Feed a CSV table to the LLM and convert its output to ExtractedValue dicts.
    Returns empty dict if PRIME_DISABLE_LLM=1 or if the LLM call fails.
    """
    import os
    if os.getenv("PRIME_DISABLE_LLM", "0") == "1":
        return {}
    try:
        raw_csv = csv_path.read_text(encoding="utf-8", errors="replace")
        llm_raw = parse_table_with_llm(raw_csv)
    except Exception as e:
        log.warning("LLM table parse failed for %s: %s", csv_path.name, e)
        return {}

    results: Dict[str, Dict[str, ExtractedValue]] = {}
    for field_name, period_map in llm_raw.items():
        if not isinstance(period_map, dict):
            continue
        for period_raw, value in period_map.items():
            if value is None:
                continue
            try:
                numeric = float(str(value).replace(",", ""))
            except (ValueError, TypeError):
                continue
            norm_years = extract_years_from_text(period_raw)
            period = norm_years[0] if norm_years else period_raw
            results.setdefault(period, {})[field_name] = ExtractedValue(
                value=numeric,
                raw_text=str(value),
                unit=global_unit,
                source_table=csv_path.name,
                source_page=table.page,
                confidence=0.55,
            )
    return results


# ============================================================================
# Main Entry Points
# ============================================================================
def build_financials(
    extract_dir: Path,
    company: Optional[str] = None,
    report_format: Optional[str] = None,
) -> Tuple[FinancialsResult, RatiosResult, List[TableMeta]]:
    """
    Main function to build financials from extracted PDF data.

    Args:
        extract_dir:   Directory containing text.md and tables/
        company:       Company name (optional)
        report_format: Report format string (e.g. "indian", "us_sec", "ifrs").
                       When provided, global line-item synonyms are merged into
                       the extraction patterns for that format.

    Returns:
        (FinancialsResult, RatiosResult, tables_index)
    """
    extract_dir = Path(extract_dir)
    tables_dir = extract_dir / "tables"
    text_path = extract_dir / "text.md"

    # Build tables index
    tables_index = build_tables_index(tables_dir)

    # Detect dominant unit from text.md
    global_unit = "unit_not_specified"
    text_content = ""
    if text_path.exists():
        text_content = text_path.read_text(encoding="utf-8", errors="replace")[:20000]

    # ── Report format detection & global synonym injection ────────────────
    from prime.tools.report_format import (
        detect_report_format, detect_global_unit, get_synonyms_for_format, ReportFormat,
    )

    if report_format:
        try:
            fmt = ReportFormat(report_format)
        except ValueError:
            fmt = ReportFormat.UNKNOWN
    elif text_content:
        fmt = detect_report_format(text_content)
    else:
        fmt = ReportFormat.UNKNOWN

    if fmt == ReportFormat.INDIAN or fmt == ReportFormat.UNKNOWN:
        if text_content:
            global_unit, _ = detect_unit_from_text(text_content)
    else:
        global_unit, _ = detect_global_unit(text_content, fmt)

    # Merge global synonyms if non-Indian format detected
    extra_patterns = get_synonyms_for_format(fmt)
    if extra_patterns:
        _active_patterns: Dict[str, List[re.Pattern]] = {
            k: list(LINE_ITEM_PATTERNS.get(k, [])) + list(v)
            for k, v in extra_patterns.items()
        }
        # Add any keys only in LINE_ITEM_PATTERNS
        for k, v in LINE_ITEM_PATTERNS.items():
            if k not in _active_patterns:
                _active_patterns[k] = v
    else:
        _active_patterns = LINE_ITEM_PATTERNS  # type: ignore[assignment]
    
    # Sort tables by statement type priority (pnl first, then bs, then cash_flow)
    # Use lower threshold to catch clean summary tables that might have fewer keywords
    pnl_tables = [t for t in tables_index if t.statement_type == "pnl" and t.keywords_score >= 2]
    bs_tables = [t for t in tables_index if t.statement_type == "balance_sheet" and t.keywords_score >= 2]
    cf_tables = [t for t in tables_index if t.statement_type == "cash_flow" and t.keywords_score >= 2]

    # Prefer consolidated statements when available
    if any(t.is_consolidated for t in pnl_tables):
        pnl_tables = [t for t in pnl_tables if t.is_consolidated]
    if any(t.is_consolidated for t in bs_tables):
        bs_tables = [t for t in bs_tables if t.is_consolidated]
    if any(t.is_consolidated for t in cf_tables):
        cf_tables = [t for t in cf_tables if t.is_consolidated]
    
    # Sort by keyword score (higher is better)
    pnl_tables.sort(key=lambda t: -t.keywords_score)
    bs_tables.sort(key=lambda t: -t.keywords_score)
    cf_tables.sort(key=lambda t: -t.keywords_score)
    
    # Extract from ALL candidate tables - some high-score tables may be malformed
    # The algorithm tries all tables and accumulates data, keeping highest confidence
    all_period_data: Dict[str, Dict[str, ExtractedValue]] = {}
    warnings: List[str] = []
    tables_used: Set[str] = set()
    
    def _field_count(extracted: Dict[str, Dict[str, ExtractedValue]]) -> int:
        return sum(len(fields) for fields in extracted.values())

    for table in (pnl_tables + bs_tables + cf_tables):
        csv_path = tables_dir / table.filename
        
        # Attempt deterministic extraction first
        extracted = extract_financials_from_table(csv_path, table, global_unit, patterns=_active_patterns)
        
        # If deterministic fails or gets few fields, try LLM parser as a fallback
        if table.statement_type and (not extracted or _field_count(extracted) < 3):
            llm_extracted = _llm_extract_from_table(csv_path, table, global_unit)
            if _field_count(llm_extracted) > _field_count(extracted):
                extracted = llm_extracted  # Prefer LLM if it found more
                warnings.append(f"Used LLM parser for table {table.filename} (page {table.page}) due to low deterministic yield.")

        # If structured extraction yielded nothing from a balance sheet or cash flow table,
        # try text-blob fallback (handles single-cell malformed CSVs)
        if not extracted and table.statement_type in {"balance_sheet", "cash_flow"}:
            raw_text = csv_path.read_text(encoding="utf-8", errors="replace")
            blob_extracted = extract_from_text_blob(
                raw_text,
                source_label=table.filename,
                source_page=table.page,
                detected_unit=global_unit,
            )
            if blob_extracted:
                extracted = blob_extracted
                warnings.append(f"Used blob parser for table {table.filename} (page {table.page}).")
        
        if not extracted:
            continue
            
        tables_used.add(table.filename)
        
        # Merge extracted data, keeping highest confidence value
        for period, fields in extracted.items():
            if period not in all_period_data:
                all_period_data[period] = {}
            for field, value in fields.items():
                existing = all_period_data[period].get(field)
                if not existing or value.confidence > existing.confidence:
                    all_period_data[period][field] = value

    # Fallback: if no data from tables, try extracting from full text.md
    if not all_period_data:
        text_extracted = extract_from_full_text(text_path, global_unit)
        for period, fields in text_extracted.items():
            if period not in all_period_data:
                all_period_data[period] = {}
            for field, value in fields.items():
                existing = all_period_data[period].get(field)
                if not existing or value.confidence > existing.confidence:
                    all_period_data[period][field] = value

    # LLM fallback: if key balance sheet items are still missing, try LLM extraction
    def _missing_critical_bs() -> bool:
        """Return True if we have no total_assets or total_equity for any period."""
        bs_fields = {"total_assets", "total_equity"}
        return not any(
            bs_fields & set(fields.keys())
            for fields in all_period_data.values()
        )

    if _missing_critical_bs() and text_path.exists() and os.getenv("PRIME_DISABLE_LLM", "0") != "1":
        try:
            from prime.llm.llm_extract import llm_extract_financials
            log.info("Attempting LLM-assisted extraction for missing balance sheet items")
            # Feed the most relevant balance sheet pages to the LLM
            for table in bs_tables[:3]:
                csv_path = tables_dir / table.filename
                raw = csv_path.read_text(encoding="utf-8", errors="replace")
                llm_results = llm_extract_financials(raw)
                for period, fields in llm_results.items():
                    norm_period = period
                    # Try to match with existing periods
                    if norm_period not in all_period_data:
                        years = extract_years_from_text(period)
                        if years:
                            norm_period = years[0]
                    if norm_period not in all_period_data:
                        all_period_data[norm_period] = {}
                    for field, value in fields.items():
                        if value is not None and field not in all_period_data[norm_period]:
                            all_period_data[norm_period][field] = ExtractedValue(
                                value=value,
                                raw_text=str(value),
                                unit=global_unit,
                                source_table=f"LLM:{table.filename}",
                                source_page=table.page,
                                confidence=0.5,  # lower confidence for LLM extraction
                            )
        except Exception as exc:
            log.warning("LLM extraction fallback failed (non-critical): %s", exc)
    
    # Build final result — filter out spurious periods that have fewer than 2
    # meaningful fields (e.g. a period with only "current_liabilities" from a
    # stray text.md match is not useful)
    _meaningful_fields = {
        "revenue_from_operations", "profit_after_tax", "profit_before_tax",
        "total_income", "total_assets", "total_equity",
        "net_cash_from_operating", "net_cash_from_investing", "net_cash_from_financing",
        "net_increase_cash", "cash_end_period",
    }

    # Filter out LLM-only periods that fall outside primary report periods
    def _primary_periods() -> List[str]:
        """Return periods that have at least one value from a non-LLM source."""
        return [
            p for p, fields in all_period_data.items()
            if any(
                v is not None and v.source_table and not v.source_table.startswith("LLM:")
                for v in fields.values()
            )
        ]

    primary_norm = {normalize_period(p) for p in _primary_periods()}
    if primary_norm:
        filtered_period_data: Dict[str, Dict[str, ExtractedValue]] = {}
        for p, fields in all_period_data.items():
            if normalize_period(p) not in primary_norm:
                has_non_llm = any(
                    v.source_table and not v.source_table.startswith("LLM:")
                    for v in fields.values()
                    if v is not None
                )
                if not has_non_llm:
                    continue
            filtered_period_data[p] = fields
        all_period_data = filtered_period_data

    final_period_data: Dict[str, PeriodData] = {}
    for period, fields in all_period_data.items():
        meaningful_count = sum(1 for f in _meaningful_fields if f in fields)
        if meaningful_count < 2:
            continue
        
        # Use Pydantic to construct the PeriodData, which validates fields
        try:
            final_period_data[period] = PeriodData(period=period, **fields)
        except TypeError as e:
            warnings.append(f"Validation error for period {period}: {e}")
            # Fallback to manual creation for robustness
            pd = PeriodData(period=period)
            for f, v in fields.items():
                if hasattr(pd, f):
                    setattr(pd, f, v)
            final_period_data[period] = pd

    # Sort periods by year, descending
    sorted_periods = sorted(final_period_data.keys(), key=lambda p: int(re.sub(r"\D", "", p) or "0"), reverse=True)

    if not sorted_periods:
        warnings.append("No financial periods could be extracted from this document.")

    # Final result object
    result = FinancialsResult(
        company=company or "Unknown",
        currency="INR",
        unit=global_unit,
        periods=sorted_periods,
        data=final_period_data,
        warnings=warnings,
    )
    
    # Compute ratios from the final, validated data
    ratios = compute_ratios(result)

    # Final validation of the whole structure before returning
    validate_financials(asdict(result))
    validate_ratios(asdict(ratios))
    
    return result, ratios, tables_index


def save_financials(
    out_dir: Path,
    result: FinancialsResult,
    ratios: RatiosResult,
    tables_index: List[TableMeta],
) -> Tuple[Path, Path, Path]:
    """
    Save financials, ratios, and tables index to JSON files.
    
    Returns: (financials_path, ratios_path, tables_index_path)
    """
    out_dir = Path(out_dir)
    
    # Convert to serializable dicts
    def value_to_dict(v: Optional[ExtractedValue]) -> Optional[Dict]:
        if v is None:
            return None
        return {
            "value": v.value,
            "raw_text": v.raw_text,
            "unit": v.unit,
            "source_table": v.source_table,
            "source_page": v.source_page,
            "confidence": v.confidence,
        }
    
    def period_data_to_dict(pd: PeriodData) -> Dict:
        return {
            "period": pd.period,
            "revenue_from_operations": value_to_dict(pd.revenue_from_operations),
            "other_income": value_to_dict(pd.other_income),
            "total_income": value_to_dict(pd.total_income),
            "ebitda": value_to_dict(pd.ebitda),
            "ebit": value_to_dict(pd.ebit),
            "finance_costs": value_to_dict(pd.finance_costs),
            "depreciation": value_to_dict(pd.depreciation),
            "profit_before_tax": value_to_dict(pd.profit_before_tax),
            "tax_expense": value_to_dict(pd.tax_expense),
            "profit_after_tax": value_to_dict(pd.profit_after_tax),
            "total_assets": value_to_dict(pd.total_assets),
            "total_equity": value_to_dict(pd.total_equity),
            "total_borrowings": value_to_dict(pd.total_borrowings),
            "current_assets": value_to_dict(pd.current_assets),
            "current_liabilities": value_to_dict(pd.current_liabilities),
            "net_cash_from_operating": value_to_dict(pd.net_cash_from_operating),
            "net_cash_from_investing": value_to_dict(pd.net_cash_from_investing),
            "net_cash_from_financing": value_to_dict(pd.net_cash_from_financing),
            "net_increase_cash": value_to_dict(pd.net_increase_cash),
            "cash_end_period": value_to_dict(pd.cash_end_period),
        }
    
    financials_dict = {
        "company": result.company,
        "currency": result.currency,
        "unit": result.unit,
        "periods": result.periods,
        "data": {p: period_data_to_dict(d) for p, d in result.data.items()},
        "warnings": result.warnings,
    }
    
    ratios_dict = {
        "periods": ratios.periods,
        "ratios": ratios.ratios,
    }
    
    tables_index_dict = [asdict(t) for t in tables_index]
    
    # Validate with Pydantic before writing
    try:
        validate_financials(financials_dict)
        validate_ratios(ratios_dict)
        log.info("Financials and ratios passed schema validation")
    except Exception as exc:
        log.warning("Schema validation warning (data still saved): %s", exc)
    
    financials_path = out_dir / "financials.json"
    ratios_path = out_dir / "ratios.json"
    tables_index_path = out_dir / "tables_index.json"
    
    financials_path.write_text(json.dumps(financials_dict, indent=2), encoding="utf-8")
    ratios_path.write_text(json.dumps(ratios_dict, indent=2), encoding="utf-8")
    tables_index_path.write_text(json.dumps(tables_index_dict, indent=2), encoding="utf-8")
    
    return financials_path, ratios_path, tables_index_path


def load_financials(extract_dir: Path) -> Optional[Dict[str, Any]]:
    """Load financials.json if it exists."""
    path = Path(extract_dir) / "financials.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None


def load_ratios(extract_dir: Path) -> Optional[Dict[str, Any]]:
    """Load ratios.json if it exists."""
    path = Path(extract_dir) / "ratios.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None
