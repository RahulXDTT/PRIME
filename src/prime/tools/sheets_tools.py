from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional


def _load_credentials(creds: Optional[str]) -> Any:
    """Load service account credentials from file path or JSON string."""
    creds = creds or os.getenv("PRIME_SHEETS_CREDENTIALS")
    if not creds:
        raise ValueError("Missing credentials. Set PRIME_SHEETS_CREDENTIALS or pass --credentials.")

    # Defer import to keep dependency optional.
    from google.oauth2.service_account import Credentials

    if Path(creds).expanduser().exists():
        return Credentials.from_service_account_file(creds, scopes=["https://www.googleapis.com/auth/spreadsheets"])

    try:
        info = json.loads(creds)
    except json.JSONDecodeError as exc:
        raise ValueError("Credentials must be a file path or JSON string.") from exc

    return Credentials.from_service_account_info(info, scopes=["https://www.googleapis.com/auth/spreadsheets"])


def _build_service(creds: Optional[str]) -> Any:
    # Defer import to keep dependency optional.
    from googleapiclient.discovery import build

    credentials = _load_credentials(creds)
    return build("sheets", "v4", credentials=credentials, cache_discovery=False)


def _to_rows(financials: Dict[str, Any], ratios: Dict[str, Any]) -> Dict[str, List[List[Any]]]:
    periods = financials.get("periods", [])
    data = financials.get("data", {})

    def _val(period: str, key: str) -> Any:
        entry = data.get(period, {}).get(key)
        if isinstance(entry, dict):
            return entry.get("value")
        return None

    fin_rows: List[List[Any]] = []
    fin_rows.append(["Metric"] + periods)

    metrics = [
        ("Revenue from Operations", "revenue_from_operations"),
        ("Other Income", "other_income"),
        ("Total Income", "total_income"),
        ("EBITDA", "ebitda"),
        ("EBIT", "ebit"),
        ("Finance Costs", "finance_costs"),
        ("Depreciation", "depreciation"),
        ("Profit Before Tax", "profit_before_tax"),
        ("Tax Expense", "tax_expense"),
        ("Profit After Tax", "profit_after_tax"),
        ("Total Assets", "total_assets"),
        ("Total Equity", "total_equity"),
        ("Total Borrowings", "total_borrowings"),
        ("Current Assets", "current_assets"),
        ("Current Liabilities", "current_liabilities"),
        ("Net Increase Cash", "net_increase_cash"),
        ("Cash End Period", "cash_end_period"),
    ]

    for label, key in metrics:
        fin_rows.append([label] + [_val(p, key) for p in periods])

    ratio_rows: List[List[Any]] = []
    ratio_rows.append(["Ratio"] + periods)
    ratio_defs = [
        ("Net Margin (%)", "net_margin_pct"),
        ("ROE (%)", "roe_pct"),
        ("ROA (%)", "roa_pct"),
        ("Debt/Equity", "debt_to_equity"),
        ("Current Ratio", "current_ratio"),
        ("Interest Coverage", "interest_coverage"),
    ]

    ratio_data = ratios.get("ratios", {}) if ratios else {}
    for label, key in ratio_defs:
        row = [label]
        rd = ratio_data.get(key, {})
        for p in periods:
            row.append(rd.get(p))
        ratio_rows.append(row)

    return {
        "Financials": fin_rows,
        "Ratios": ratio_rows,
    }


def export_financials_to_sheets(
    financials: Dict[str, Any],
    ratios: Dict[str, Any],
    sheet_id: Optional[str] = None,
    credentials: Optional[str] = None,
) -> None:
    """Export financials/ratios to Google Sheets tabs."""
    sheet_id = sheet_id or os.getenv("PRIME_SHEETS_ID")
    if not sheet_id:
        raise ValueError("Missing sheet id. Set PRIME_SHEETS_ID or pass --sheet-id.")

    service = _build_service(credentials)
    rows_by_tab = _to_rows(financials, ratios)

    for tab, values in rows_by_tab.items():
        body = {"values": values}
        service.spreadsheets().values().update(
            spreadsheetId=sheet_id,
            range=f"{tab}!A1",
            valueInputOption="RAW",
            body=body,
        ).execute()
