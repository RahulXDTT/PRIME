# tests/test_report_format.py
"""Unit tests for report_format.py."""
from __future__ import annotations

import pytest

from prime.tools.report_format import (
    ReportFormat,
    detect_global_unit,
    detect_report_format,
    get_synonyms_for_format,
    US_GAAP_SYNONYMS,
    IFRS_SYNONYMS,
)


# ---------------------------------------------------------------------------
# detect_report_format
# ---------------------------------------------------------------------------

class TestDetectReportFormat:
    def test_detects_indian(self):
        text = (
            "Annual Report FY2023. "
            "The Company follows Ind AS accounting standards as required under the Companies Act, 2013. "
            "Revenue is stated in ₹ crore. "
            "Listed on BSE and NSE. "
        )
        result = detect_report_format(text)
        assert result == ReportFormat.INDIAN

    def test_detects_us_sec_10k(self):
        text = (
            "ANNUAL REPORT PURSUANT TO FORM 10-K "
            "Securities and Exchange Commission Washington, D.C. 20549 "
            "United States GAAP "
            "Exhibit 21 list of subsidiaries "
        )
        result = detect_report_format(text)
        assert result == ReportFormat.US_SEC

    def test_detects_ifrs(self):
        text = (
            "The Company prepares its consolidated financial statements in accordance with "
            "International Financial Reporting Standards (IFRS) as issued by the IASB. "
            "IAS 1 Presentation of Financial Statements. "
        )
        result = detect_report_format(text)
        assert result == ReportFormat.IFRS

    def test_us_sec_wins_over_ifrs(self):
        """Many non-US companies file SEC 20-F using IFRS; SEC flag should dominate."""
        text = (
            "FORM 20-F Securities and Exchange Commission "
            "IFRS as adopted by the European Union. "
            "IAS 36 impairment testing. "
            "U.S. GAAP reconciliation. "
        )
        result = detect_report_format(text)
        assert result == ReportFormat.US_SEC

    def test_unknown_on_generic_text(self):
        text = "Lorem ipsum dolor sit amet, consectetur adipiscing elit."
        result = detect_report_format(text)
        assert result == ReportFormat.UNKNOWN

    def test_single_indian_signal(self):
        text = "Figures are stated in ₹ lakhs."
        result = detect_report_format(text)
        assert result == ReportFormat.INDIAN

    def test_single_sec_signal(self):
        text = "Prepared under U.S. GAAP for our fiscal year ended December 31, 2022."
        result = detect_report_format(text)
        assert result == ReportFormat.US_SEC

    def test_single_ifrs_signal(self):
        text = "We comply with IFRS standards."
        result = detect_report_format(text)
        assert result == ReportFormat.IFRS

    def test_returns_str_enum(self):
        result = detect_report_format("₹ rupees Ind AS")
        assert isinstance(result, ReportFormat)
        assert result.value == "indian"


# ---------------------------------------------------------------------------
# detect_global_unit
# ---------------------------------------------------------------------------

class TestDetectGlobalUnit:
    def test_us_sec_billions(self):
        text = "All amounts are in $ billions unless stated otherwise."
        label, mult = detect_global_unit(text, ReportFormat.US_SEC)
        assert "B" in label
        assert mult == 1e9

    def test_us_sec_millions(self):
        text = "Amounts in millions of dollars."
        label, mult = detect_global_unit(text, ReportFormat.US_SEC)
        assert mult == 1e6

    def test_ifrs_euro_millions(self):
        text = "Stated in € millions."
        label, mult = detect_global_unit(text, ReportFormat.IFRS)
        assert "€" in label
        assert mult == 1e6

    def test_ifrs_gbp_fallback(self):
        text = "Amounts stated in £ millions."
        label, mult = detect_global_unit(text, ReportFormat.IFRS)
        assert "£" in label
        assert mult == 1e6

    def test_unknown_format_defaults_to_usd(self):
        text = "Revenue was $500 million."
        label, mult = detect_global_unit(text, ReportFormat.UNKNOWN)
        assert mult == 1e6

    def test_no_unit_found(self):
        text = "No currency information here."
        label, mult = detect_global_unit(text, ReportFormat.US_SEC)
        assert label == "unit_not_specified"
        assert mult == 1.0


# ---------------------------------------------------------------------------
# get_synonyms_for_format
# ---------------------------------------------------------------------------

class TestGetSynonymsForFormat:
    def test_us_sec_returns_gaap_synonyms(self):
        synonyms = get_synonyms_for_format(ReportFormat.US_SEC)
        assert synonyms is US_GAAP_SYNONYMS
        assert "revenue_from_operations" in synonyms

    def test_us_gaap_returns_gaap_synonyms(self):
        synonyms = get_synonyms_for_format(ReportFormat.US_GAAP)
        assert synonyms is US_GAAP_SYNONYMS

    def test_ifrs_returns_ifrs_synonyms(self):
        synonyms = get_synonyms_for_format(ReportFormat.IFRS)
        assert synonyms is IFRS_SYNONYMS

    def test_indian_returns_empty(self):
        synonyms = get_synonyms_for_format(ReportFormat.INDIAN)
        assert synonyms == {}

    def test_unknown_returns_empty(self):
        synonyms = get_synonyms_for_format(ReportFormat.UNKNOWN)
        assert synonyms == {}

    def test_gaap_synonym_patterns_are_compiled(self):
        import re
        synonyms = get_synonyms_for_format(ReportFormat.US_SEC)
        for key, patterns in synonyms.items():
            for p in patterns:
                assert isinstance(p, re.Pattern), f"{key} pattern is not compiled: {p!r}"

    def test_gaap_revenue_pattern_matches(self):
        synonyms = get_synonyms_for_format(ReportFormat.US_SEC)
        revenue_patterns = synonyms.get("revenue_from_operations", [])
        assert any(p.search("Net revenues for the year") for p in revenue_patterns)
        assert any(p.search("Net sales increased") for p in revenue_patterns)

    def test_ifrs_revenue_pattern_matches(self):
        synonyms = get_synonyms_for_format(ReportFormat.IFRS)
        revenue_patterns = synonyms.get("revenue_from_operations", [])
        assert revenue_patterns, "IFRS synonyms should have revenue patterns"
        assert any(p.search("Revenue from contracts with customers") for p in revenue_patterns)


# ---------------------------------------------------------------------------
# ReportFormat enum behaviour
# ---------------------------------------------------------------------------

class TestReportFormatEnum:
    def test_string_equality(self):
        assert ReportFormat.INDIAN == "indian"
        assert ReportFormat.US_SEC == "us_sec"
        assert ReportFormat.IFRS == "ifrs"

    def test_from_string(self):
        assert ReportFormat("indian") == ReportFormat.INDIAN

    def test_all_members_present(self):
        members = {m.value for m in ReportFormat}
        assert "indian" in members
        assert "us_sec" in members
        assert "ifrs" in members
        assert "us_gaap" in members
        assert "unknown" in members
