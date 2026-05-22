"""
Example PRIME plugin: DuPont Decomposition.

Place this file (or any *.py file) in skills/user_custom/ to activate it.
This plugin adds a 3-factor DuPont ROE decomposition to the ratios output
and appends a short DuPont section to the report.

Factors:
  ROE = Net Margin × Asset Turnover × Equity Multiplier
      = (PAT / Revenue) × (Revenue / Assets) × (Assets / Equity)
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def _safe_div(a: Optional[float], b: Optional[float]) -> Optional[float]:
    if a is None or b is None or b == 0:
        return None
    return round(a / b, 4)


def on_ratios(financials: Dict[str, Any], ratios: Dict[str, Any]) -> Dict[str, Any]:
    """Add DuPont decomposition ratios."""
    ratios_dict = ratios.setdefault("ratios", {})

    for period in financials.get("periods", []):
        pd = financials.get("data", {}).get(period, {})

        def _val(key: str) -> Optional[float]:
            entry = pd.get(key)
            return entry.get("value") if isinstance(entry, dict) else None

        rev   = _val("revenue_from_operations")
        pat   = _val("profit_after_tax")
        ta    = _val("total_assets")
        te    = _val("total_equity")

        net_margin      = _safe_div(pat, rev)
        asset_turnover  = _safe_div(rev, ta)
        equity_mult     = _safe_div(ta, te)

        if net_margin is not None:
            ratios_dict.setdefault("dupont_net_margin", {})[period] = net_margin
        if asset_turnover is not None:
            ratios_dict.setdefault("dupont_asset_turnover", {})[period] = asset_turnover
        if equity_mult is not None:
            ratios_dict.setdefault("dupont_equity_multiplier", {})[period] = equity_mult

        # Computed ROE via DuPont (as a sanity check)
        if net_margin is not None and asset_turnover is not None and equity_mult is not None:
            ratios_dict.setdefault("dupont_roe", {})[period] = round(
                net_margin * asset_turnover * equity_mult, 4
            )

    return ratios


def on_report(report_lines: List[str], state: Dict[str, Any]) -> List[str]:
    """Append a DuPont analysis section to the report."""
    ratios = state.get("_ratios", {})
    if not ratios:
        return report_lines

    periods = list(
        (ratios.get("ratios", {}).get("dupont_roe") or {}).keys()
    )
    if not periods:
        return report_lines

    lines = [
        "",
        "---",
        "",
        "## DuPont Analysis (Plugin)",
        "",
        "> ROE = Net Margin × Asset Turnover × Equity Multiplier",
        "",
    ]

    header    = "| Period | Net Margin | Asset Turnover | Equity Multiplier | DuPont ROE |"
    separator = "|---|---:|---:|---:|---:|"
    lines.extend([header, separator])

    def _pct(v: Optional[float]) -> str:
        return f"{v*100:.2f}%" if v is not None else "—"

    def _x(v: Optional[float]) -> str:
        return f"{v:.2f}×" if v is not None else "—"

    for period in periods:
        r = ratios.get("ratios", {})
        nm  = r.get("dupont_net_margin", {}).get(period)
        at  = r.get("dupont_asset_turnover", {}).get(period)
        em  = r.get("dupont_equity_multiplier", {}).get(period)
        roe = r.get("dupont_roe", {}).get(period)
        lines.append(f"| {period} | {_pct(nm)} | {_x(at)} | {_x(em)} | {_pct(roe)} |")

    lines.append("")
    report_lines.extend(lines)
    return report_lines
