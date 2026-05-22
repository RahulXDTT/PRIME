from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from prime.tools.financials_tools import _sort_key_fy_quarter, normalize_period


def _autosize(ws, max_cols: int = 12) -> None:
    """Auto-size columns based on header length."""
    for c in range(1, max_cols + 1):
        v = ws.cell(row=1, column=c).value
        if isinstance(v, str) and v.strip():
            ws.column_dimensions[get_column_letter(c)].width = min(max(12, len(v) + 2), 40)


def _apply_header_style(ws, row: int = 1, max_cols: int = 10) -> None:
    """Apply header styling."""
    header_font = Font(bold=True)
    header_fill = PatternFill(start_color="E0E0E0", end_color="E0E0E0", fill_type="solid")
    for c in range(1, max_cols + 1):
        cell = ws.cell(row=row, column=c)
        cell.font = header_font
        cell.fill = header_fill


def create_financial_model_workbook(
    out_path: str | Path,
    company: Optional[str] = None,
    financials: Optional[Dict[str, Any]] = None,
    ratios: Optional[Dict[str, Any]] = None,
) -> Path:
    """
    Create a financial model workbook populated with extracted data.
    
    Args:
        out_path: Output Excel file path
        company: Company name
        financials: Financials data dict (from financials.json)
        ratios: Ratios data dict (from ratios.json)
    
    Returns:
        Path to created workbook
    """
    out_path = Path(out_path).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()

    # Get periods from financials and sort them
    periods: List[str] = []
    if financials and financials.get("periods"):
        # Use the same sorting logic as the CLI for consistency
        raw_periods = financials["periods"]
        # We need to normalize for sorting, but keep the raw names for data lookup
        sorted_raw_periods = sorted(raw_periods, key=_sort_key_fy_quarter, reverse=True)
        
        periods = sorted_raw_periods[:5]  # Max 5 periods
    
    if not periods:
        periods = ["FY-2", "FY-1", "FY"]

    # --- Inputs Sheet
    ws_inputs = wb.active
    ws_inputs.title = "Inputs"
    
    # Header row - display normalized period names for clarity
    normalized_headers = [normalize_period(p) for p in periods]
    ws_inputs.append(["Metric", "Unit"] + normalized_headers + ["Notes"])
    _apply_header_style(ws_inputs, row=1, max_cols=len(periods) + 3)
    
    # Unit
    unit = financials.get("unit", "₹") if financials else "₹"
    
    # Define metrics to extract
    input_metrics = [
        ("Revenue from Operations", "revenue_from_operations"),
        ("Other Income", "other_income"),
        ("Total Income", "total_income"),
        ("EBITDA", "ebitda"),
        ("EBIT", "ebit"),
        ("Finance Costs", "finance_costs"),
        ("Depreciation", "depreciation"),
        ("Profit Before Tax", "profit_before_tax"),
        ("Tax Expense", "tax_expense"),
        ("Profit After Tax (PAT)", "profit_after_tax"),
        ("", None),  # Spacer
        ("Total Assets", "total_assets"),
        ("Total Equity", "total_equity"),
        ("Total Borrowings", "total_borrowings"),
        ("Current Assets", "current_assets"),
        ("Current Liabilities", "current_liabilities"),
    ]
    
    for label, key in input_metrics:
        if key is None:
            ws_inputs.append([""])
            continue
        
        row = [label, unit]
        notes_parts = []
        
        for period in periods:
            value = None
            if financials and financials.get("data"):
                pdata = financials["data"].get(period, {})
                field = pdata.get(key)
                if field and field.get("value") is not None:
                    value = field["value"]
                    # Add source to notes
                    src = field.get("source_table", "")
                    if src and src not in notes_parts:
                        notes_parts.append(f"p{field.get('source_page', '?')}")
            row.append(value if value is not None else "")
        
        row.append(", ".join(notes_parts) if notes_parts else "")
        ws_inputs.append(row)
    
    _autosize(ws_inputs, max_cols=len(periods) + 3)

    # --- Ratios Sheet
    ws_ratios = wb.create_sheet("Ratios")
    
    ws_ratios.append(["Ratio"] + normalized_headers + ["Formula"])
    _apply_header_style(ws_ratios, row=1, max_cols=len(periods) + 2)
    
    ratio_definitions = [
        ("Net Margin (%)", "net_margin_pct", "PAT / Revenue × 100"),
        ("ROE (%)", "roe_pct", "PAT / Total Equity × 100"),
        ("ROA (%)", "roa_pct", "PAT / Total Assets × 100"),
        ("Debt/Equity", "debt_to_equity", "Total Borrowings / Total Equity"),
        ("Current Ratio", "current_ratio", "Current Assets / Current Liabilities"),
        ("Interest Coverage", "interest_coverage", "EBIT / Finance Costs"),
    ]
    
    for label, key, formula in ratio_definitions:
        row = [label]
        for period in periods:
            value = None
            if ratios and ratios.get("ratios"):
                ratio_data = ratios["ratios"].get(key, {})
                value = ratio_data.get(period)
            row.append(value if value is not None else "")
        row.append(formula)
        ws_ratios.append(row)
    
    _autosize(ws_ratios, max_cols=len(periods) + 2)

    # --- Summary Sheet
    ws_summary = wb.create_sheet("Summary")
    
    ws_summary.append(["PRIME Financial Model"])
    ws_summary.cell(row=1, column=1).font = Font(bold=True, size=14)
    ws_summary.append([])
    ws_summary.append(["Company", company or "Unknown"])
    ws_summary.append(["Currency", financials.get("currency", "INR") if financials else "INR"])
    ws_summary.append(["Unit", unit])
    ws_summary.append(["Periods", ", ".join(normalized_headers)])
    ws_summary.append([])
    
    # Warnings
    ws_summary.append(["Data Quality Notes:"])
    ws_summary.cell(row=8, column=1).font = Font(bold=True)
    
    if financials and financials.get("warnings"):
        for i, warning in enumerate(financials["warnings"][:5]):
            ws_summary.append([f"  - {warning}"])
    else:
        ws_summary.append(["  - No significant issues detected"])
    
    ws_summary.append([])
    ws_summary.append(["Disclaimer:"])
    ws_summary.cell(row=ws_summary.max_row, column=1).font = Font(bold=True)
    ws_summary.append(["Educational only. Not investment advice."])
    ws_summary.append(["Generated by PRIME - Processing Reports for Intelligence, Metrics & Extraction"])
    
    ws_summary.column_dimensions["A"].width = 60

    # --- Metadata Sheet (hidden)
    ws_meta = wb.create_sheet("_meta")
    ws_meta.append(["key", "value"])
    ws_meta.append(["company", company or ""])
    ws_meta.append(["generator", "PRIME excel_tools v2"])
    ws_meta.append(["unit", unit])
    ws_meta.append(["periods_count", len(periods)])
    
    # Hide metadata sheet
    ws_meta.sheet_state = "hidden"

    wb.save(out_path)
    return out_path