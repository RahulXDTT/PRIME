# src/prime/tools/report_format.py
"""
Non-Indian / global report format detection and normalization.

Supports:
  • Indian annual reports (Ind AS / SEBI / Ministry of Corporate Affairs)
  • US SEC filings  — 10-K (annual), 10-Q (quarterly), 20-F (foreign private issuers)
  • IFRS-based reports (EU, UK, rest-of-world)
  • US GAAP standalone (distinct from SEC filings in edge cases)

Outputs a `ReportFormat` enum value that controls:
  1. Which skill files are injected into the LLM system prompt.
  2. Which currency / unit patterns to use.
  3. Which line-item synonyms to try during deterministic extraction.
"""
from __future__ import annotations

import re
from enum import Enum
from typing import Dict, List, Optional, Tuple

from prime.core.logging import get_logger

log = get_logger("report_format")


class ReportFormat(str, Enum):
    INDIAN = "indian"          # Ind AS | Indian GAAP | MCA filing
    US_SEC = "us_sec"          # SEC 10-K / 10-Q / 20-F
    IFRS = "ifrs"              # IFRS (non-Indian, non-US)
    US_GAAP = "us_gaap"        # US GAAP but NOT filed with SEC
    UNKNOWN = "unknown"


# ---------------------------------------------------------------------------
# Detection heuristics
# ---------------------------------------------------------------------------

_INDIAN_PATTERNS = [
    re.compile(r"\bind\s*as\b", re.I),
    re.compile(r"\bsebi\b", re.I),
    re.compile(r"\bministry\s+of\s+corporate\s+affairs\b", re.I),
    re.compile(r"\bcompanies\s+act,?\s*201[36]\b", re.I),
    re.compile(r"\bstock\s+exchange\b.*\b(bse|nse|bombay|national)\b", re.I),
    re.compile(r"₹|rupees?|inr\b", re.I),
    re.compile(r"\blakh|crore\b", re.I),
]

_US_SEC_PATTERNS = [
    re.compile(r"\bform\s+10-[kq]\b", re.I),
    re.compile(r"\bform\s+20-f\b", re.I),
    re.compile(r"\bsecurities\s+and\s+exchange\s+commission\b", re.I),
    re.compile(r"\bsec\.?\s+filing\b", re.I),
    re.compile(r"\bexhibit\s+\d+\b.*\b(securities|exchange)\b", re.I),
    re.compile(r"\bgaap\b.*\bunited\s+states\b", re.I),
    re.compile(r"\bu\.?s\.?\s+gaap\b", re.I),
    re.compile(r"\bfiscal\s+year\s+ended.*\b(january|february|march|april|may|june|july|august|september|october|november|december)\b", re.I),
]

_IFRS_PATTERNS = [
    re.compile(r"\bifrs\b", re.I),
    re.compile(r"\binternational\s+financial\s+reporting\s+standards\b", re.I),
    re.compile(r"\bias\s+\d+\b", re.I),      # IAS 1, IAS 36 …
    re.compile(r"\bifric\b", re.I),
    re.compile(r"\biasb\b", re.I),
]


def detect_report_format(text: str) -> ReportFormat:
    """
    Detect the accounting standard / filing regime from the report text.
    Scores each format and returns the highest-scoring one.
    US SEC detection wins over IFRS if both score > 0 (many non-US SEC filers also use IFRS).
    """
    text_sample = text[:10_000]  # Only scan the beginning for speed

    indian_score = sum(1 for p in _INDIAN_PATTERNS if p.search(text_sample))
    us_sec_score = sum(1 for p in _US_SEC_PATTERNS if p.search(text_sample))
    ifrs_score   = sum(1 for p in _IFRS_PATTERNS   if p.search(text_sample))

    log.debug("Format scores — Indian: %d, US SEC: %d, IFRS: %d", indian_score, us_sec_score, ifrs_score)

    if indian_score >= 2:
        return ReportFormat.INDIAN
    if us_sec_score >= 2:
        return ReportFormat.US_SEC
    if ifrs_score >= 2:
        return ReportFormat.IFRS
    if indian_score == 1:
        return ReportFormat.INDIAN
    if us_sec_score == 1:
        return ReportFormat.US_SEC
    if ifrs_score == 1:
        return ReportFormat.IFRS
    return ReportFormat.UNKNOWN


# ---------------------------------------------------------------------------
# Currency / unit patterns per format
# ---------------------------------------------------------------------------

# Each entry: (compiled pattern, display label, base multiplier to base currency unit)
CurrencyPattern = Tuple[re.Pattern, str, float]

_US_UNIT_PATTERNS: List[CurrencyPattern] = [
    (re.compile(r"\$\s*in\s*billions?|\bin\s*billions?|\$\s*billions?|billions?|bn\b", re.I), "$ B", 1e9),
    (re.compile(r"\$\s*in\s*millions?|\bin\s*millions?|\$\s*millions?|millions?|mn\b|mm\b", re.I), "$ M", 1e6),
    (re.compile(r"\$\s*in\s*thousands?|\bin\s*thousands?|\$\s*thousands?|thousands?\b|k\b", re.I), "$ K", 1e3),
    (re.compile(r"\$|\busd\b|\bu\.?s\.?\s+dollar", re.I), "$", 1),
]

_EUR_UNIT_PATTERNS: List[CurrencyPattern] = [
    (re.compile(r"€\s*in\s*billions?|\bin\s*billions?|billions?|bn\b", re.I), "€ B", 1e9),
    (re.compile(r"€\s*in\s*millions?|\bin\s*millions?|millions?|mn\b|mm\b", re.I), "€ M", 1e6),
    (re.compile(r"€|\beur\b|\beuro\b", re.I), "€", 1),
]

_GBP_UNIT_PATTERNS: List[CurrencyPattern] = [
    (re.compile(r"£\s*in\s*billions?|billions?|bn\b", re.I), "£ B", 1e9),
    (re.compile(r"£\s*in\s*millions?|millions?|mn\b|mm\b", re.I), "£ M", 1e6),
    (re.compile(r"£|\bgbp\b|\bpound\b", re.I), "£", 1),
]


def detect_global_unit(text: str, fmt: ReportFormat) -> Tuple[str, float]:
    """
    Detect currency unit for non-Indian reports.
    Returns (label, multiplier).
    """
    patterns: List[CurrencyPattern] = []
    if fmt in (ReportFormat.US_SEC, ReportFormat.US_GAAP):
        patterns = _US_UNIT_PATTERNS
    elif fmt == ReportFormat.IFRS:
        # Check currency symbol order: EUR > GBP > USD
        if re.search(r"€|\beur\b", text[:5000], re.I):
            patterns = _EUR_UNIT_PATTERNS
        elif re.search(r"£|\bgbp\b", text[:5000], re.I):
            patterns = _GBP_UNIT_PATTERNS
        else:
            patterns = _US_UNIT_PATTERNS  # default to USD for English IFRS
    else:
        patterns = _US_UNIT_PATTERNS

    for pattern, label, multiplier in patterns:
        if pattern.search(text[:8000]):
            return label, multiplier
    return "unit_not_specified", 1.0


# ---------------------------------------------------------------------------
# Line-item synonyms by format
# ---------------------------------------------------------------------------

# Mapping: canonical_key → list of regex patterns for that format
# Complements the existing Indian synonyms in financials_tools.py

US_GAAP_SYNONYMS: Dict[str, List[re.Pattern]] = {
    "revenue_from_operations": [
        re.compile(r"\b(net\s+)?revenues?\b", re.I),
        re.compile(r"\bnet\s+sales\b", re.I),
        re.compile(r"\btotal\s+revenues?\b", re.I),
        re.compile(r"\boperating\s+revenues?\b", re.I),
    ],
    "other_income": [
        re.compile(r"\bother\s+(income|revenue)\b", re.I),
        re.compile(r"\bnon-?operating\s+income\b", re.I),
        re.compile(r"\binterest\s+income\b", re.I),
    ],
    "total_income": [
        re.compile(r"\btotal\s+(net\s+)?revenues?\b", re.I),
        re.compile(r"\btotal\s+income\b", re.I),
    ],
    "ebitda": [
        re.compile(r"\bebitda\b", re.I),
        re.compile(r"\badjusted\s+ebitda\b", re.I),
    ],
    "ebit": [
        re.compile(r"\bebit\b", re.I),
        re.compile(r"\boperating\s+income\b", re.I),
        re.compile(r"\bincome\s+from\s+operations\b", re.I),
    ],
    "finance_costs": [
        re.compile(r"\binterest\s+expense\b", re.I),
        re.compile(r"\bfinancing\s+costs?\b", re.I),
        re.compile(r"\binterest\s+and\s+(?:debt\s+)?expense\b", re.I),
    ],
    "profit_before_tax": [
        re.compile(r"\bincome\s+before\s+(?:income\s+)?tax(es)?\b", re.I),
        re.compile(r"\bpre-?tax\s+income\b", re.I),
        re.compile(r"\bearnings\s+before\s+(?:income\s+)?tax(es)?\b", re.I),
    ],
    "tax_expense": [
        re.compile(r"\bincome\s+tax\s+(expense|provision)\b", re.I),
        re.compile(r"\bprovision\s+for\s+income\s+taxes?\b", re.I),
    ],
    "profit_after_tax": [
        re.compile(r"\bnet\s+income\b", re.I),
        re.compile(r"\bnet\s+(earnings?|profit)\b", re.I),
        re.compile(r"\bincome\s+attributable\s+to\s+(common|shareholders?)\b", re.I),
    ],
    "total_assets": [
        re.compile(r"\btotal\s+assets\b", re.I),
    ],
    "total_equity": [
        re.compile(r"\btotal\s+(stockholders?|shareholders?|equity)\b", re.I),
        re.compile(r"\btotal\s+(owners?\'?\s+)?equity\b", re.I),
    ],
    "total_borrowings": [
        re.compile(r"\btotal\s+(long-?term\s+)?debt\b", re.I),
        re.compile(r"\bnotes?\s+payable\b", re.I),
        re.compile(r"\blong-?term\s+borrowings?\b", re.I),
    ],
    "current_assets": [
        re.compile(r"\btotal\s+current\s+assets\b", re.I),
    ],
    "current_liabilities": [
        re.compile(r"\btotal\s+current\s+liabilities\b", re.I),
        re.compile(r"\baccrued\s+liabilities\b", re.I),
    ],
    "depreciation": [
        re.compile(r"\bdepreciation\s+(?:and\s+amortization)?\b", re.I),
        re.compile(r"\bd&a\b|\bda\b", re.I),
    ],
    "net_cash_from_operating": [
        re.compile(r"\bnet\s+cash\s+(?:provided\s+by|from)\s+operating\s+activities\b", re.I),
        re.compile(r"\bcash\s+flows?\s+from\s+operations\b", re.I),
    ],
    "net_cash_from_investing": [
        re.compile(r"\bnet\s+cash\s+(?:used\s+in|from)\s+investing\s+activities\b", re.I),
    ],
    "net_cash_from_financing": [
        re.compile(r"\bnet\s+cash\s+(?:used\s+in|from)\s+financing\s+activities\b", re.I),
    ],
    "net_increase_cash": [
        re.compile(r"\bnet\s+(increase|decrease)\s+in\s+cash\b", re.I),
        re.compile(r"\bnet\s+change\s+in\s+cash\b", re.I),
    ],
    "cash_end_period": [
        re.compile(r"\bcash\s+(?:and\s+cash\s+equivalents\s+)?at\s+(?:end|close)\s+of\s+(?:period|year)\b", re.I),
        re.compile(r"\bending\s+cash\b", re.I),
    ],
}

IFRS_SYNONYMS: Dict[str, List[re.Pattern]] = {
    **US_GAAP_SYNONYMS,  # IFRS shares most US GAAP synonyms
    "revenue_from_operations": [
        re.compile(r"\brevenue\b", re.I),
        re.compile(r"\bturnover\b", re.I),           # UK/IFRS term
        re.compile(r"\bnet\s+revenue\b", re.I),
        re.compile(r"\btotal\s+revenue\b", re.I),
    ],
    "profit_after_tax": [
        re.compile(r"\bprofit\s+(?:for\s+the\s+(?:year|period))\b", re.I),
        re.compile(r"\bprofit\s+after\s+tax\b", re.I),
        re.compile(r"\bnet\s+profit\b", re.I),
    ],
    "total_equity": [
        re.compile(r"\btotal\s+equity\b", re.I),
        re.compile(r"\bequity\s+attributable\s+to\s+(?:owners?|shareholders?)\b", re.I),
    ],
}


def get_synonyms_for_format(fmt: ReportFormat) -> Dict[str, List[re.Pattern]]:
    """Return the line-item synonym mapping for the given report format."""
    if fmt == ReportFormat.IFRS:
        return IFRS_SYNONYMS
    if fmt in (ReportFormat.US_SEC, ReportFormat.US_GAAP):
        return US_GAAP_SYNONYMS
    return {}  # Indian: synonyms live in financials_tools.py


# ---------------------------------------------------------------------------
# Skill file routing for non-Indian formats
# ---------------------------------------------------------------------------

def get_skill_files_for_format(fmt: ReportFormat) -> List[str]:
    """Return additional skill file paths to inject for the given format."""
    if fmt in (ReportFormat.US_SEC, ReportFormat.US_GAAP):
        return ["global_context/sec_10k_rules.md", "global_context/normalize_units_global.md"]
    if fmt == ReportFormat.IFRS:
        return ["global_context/ifrs_rules.md", "global_context/normalize_units_global.md"]
    return []
