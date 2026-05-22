from __future__ import annotations
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Dict, Any

from prime.core.logging import get_logger

log = get_logger("controller")

from prime.agent.state import AgentState, PlanStep, StepType
from prime.tools.pdf_tools import parse_pdf
from prime.tools.sandbox_tools import run_python_in_sandbox, SandboxError
from prime.tools.excel_tools import create_financial_model_workbook
from prime.tools.financials_tools import build_financials, save_financials, load_financials, load_ratios, parse_table_with_llm, detect_unit_from_text
from prime.plugins.loader import get_registry

DISCLAIMER = "Educational only. Not investment advice."

@dataclass(frozen=True)
class AgentRunResult:
    extract_dir: Path
    report_md: Path
    sandbox_metrics_json: Optional[Path] = None
    excel_xlsx: Optional[Path] = None
    financials_json: Optional[Path] = None
    ratios_json: Optional[Path] = None


class AgentController:
    def build_plan(self, state: AgentState) -> None:
        steps = [
            PlanStep(StepType.PARSE_PDF, "Extract PDF"),
            PlanStep(StepType.STRUCTURE_FINANCIALS, "Structure financials"),  # NEW
        ]

        if state.config.run_sandbox:
            steps.append(PlanStep(StepType.SANDBOX_COMPUTE, "Sandbox compute"))

        steps.append(PlanStep(StepType.WRITE_REPORT, "Write report"))

        if state.config.generate_excel:
            steps.append(PlanStep(StepType.GENERATE_EXCEL, "Generate Excel"))

        state.plan = steps

    def _execute_step(self, step: PlanStep, state: AgentState) -> None:
        """Execute a single pipeline step."""
        if step.step_type == StepType.PARSE_PDF:
            self._step_parse_pdf(state)
        elif step.step_type == StepType.STRUCTURE_FINANCIALS:
            self._step_structure_financials(state)
        elif step.step_type == StepType.SANDBOX_COMPUTE:
            self._step_sandbox_compute(state)
        elif step.step_type == StepType.WRITE_REPORT:
            self._step_write_report(state)
        elif step.step_type == StepType.GENERATE_EXCEL:
            self._step_generate_excel(state)

    def run(self, state: AgentState) -> AgentRunResult:
        self.build_plan(state)

        for step in state.plan:
            self._execute_step(step, state)

        return AgentRunResult(
            extract_dir=state.extract_dir,
            report_md=state.report_md,
            sandbox_metrics_json=(state.extract_dir / "sandbox_metrics.json")
            if state.config.run_sandbox
            else None,
            excel_xlsx=state.excel_xlsx,
            financials_json=state.financials_json,
            ratios_json=state.ratios_json,
        )

    def _step_parse_pdf(self, state: AgentState) -> None:
        """Parse the PDF to extract text, tables, and metadata."""
        if not state.inputs.pdf_path.exists():
            raise FileNotFoundError(f"Input PDF not found: {state.inputs.pdf_path}")

        extract_dir = state.inputs.extracts_out_dir or Path("data/outputs/extracts") / state.inputs.pdf_path.stem
        res = parse_pdf(state.inputs.pdf_path, extract_dir, use_ocr=state.config.use_ocr)

        state.extract_dir = res.out_dir
        state.text_md = res.text_md
        state.tables_dir = res.tables_dir
        state.meta_json = res.meta_path

    def _step_structure_financials(self, state: AgentState) -> None:
        """Extract structured financials from tables."""
        if not state.extract_dir:
            return

        financials, ratios, tables_index = build_financials(
            state.extract_dir,
            company=state.inputs.company,
            report_format=state.config.report_format,
        )

        # ── Plugin: on_extract hook ───────────────────────────────────────
        registry = get_registry()
        if registry.loaded_count:
            from dataclasses import asdict
            from prime.tools.financials_tools import FinancialsResult, PeriodData, ExtractedValue
            import json as _json
            # Convert to plain dict, run hooks, write back
            fin_dict = json.loads(json.dumps({
                "company": financials.company,
                "currency": financials.currency,
                "unit": financials.unit,
                "periods": financials.periods,
                "data": {
                    p: {
                        k: ({"value": v.value, "raw_text": v.raw_text, "unit": v.unit,
                             "source_table": v.source_table, "source_page": v.source_page,
                             "confidence": v.confidence} if v else None)
                        for k, v in vars(pd_obj).items() if k != "period"
                    }
                    for p, pd_obj in financials.data.items()
                },
                "warnings": financials.warnings,
            }))
            fin_dict = registry.run_extract_hooks(fin_dict)

            # Plugin: on_ratios hook
            ratios_dict = {"periods": ratios.periods, "ratios": ratios.ratios}
            ratios_dict = registry.run_ratios_hooks(fin_dict, ratios_dict)
            # Store modified ratios back onto the ratios object
            ratios.ratios.update(ratios_dict.get("ratios", {}))

        fin_path, ratios_path, tables_idx_path = save_financials(
            state.extract_dir, financials, ratios, tables_index
        )

        state.financials_json = fin_path
        state.ratios_json = ratios_path
        state.tables_index_json = tables_idx_path

        # Keep in-memory for report/excel generation
        state.financials_data = load_financials(state.extract_dir) or {}
        state.ratios_data = load_ratios(state.extract_dir) or {}

    def _step_sandbox_compute(self, state: AgentState) -> None:
        if not state.extract_dir:
            return

        code = r'''
import json
from pathlib import Path
import pandas as pd

tables = Path("/work/tables").glob("*.csv")
stats = []

for t in tables:
    df = pd.read_csv(t)
    stats.append({
        "file": t.name,
        "rows": df.shape[0],
        "cols": df.shape[1],
    })

out = Path("/work/sandbox_metrics.json")
out.write_text(json.dumps(stats, indent=2))
print(out.read_text())
'''

        try:
            run_python_in_sandbox(code, workdir_host=state.extract_dir)
        except SandboxError as e:
            log.error("Sandbox execution failed: %s", e)
            state.sandbox_metrics = {"error": str(e)}

    def _step_write_report(self, state: AgentState) -> None:
        """Generate a highly detailed financial analysis report with HTML tables for Obsidian compatibility."""
        reports = state.inputs.reports_out_dir
        reports.mkdir(parents=True, exist_ok=True)

        ts = datetime.now(timezone.utc).strftime("%d %B %Y, %H:%M UTC")
        pdf = state.inputs.pdf_path
        company = state.inputs.company or "N/A"
        fin = state.financials_data or {}
        ratios = state.ratios_data or {}
        meta_text = state.meta_json.read_text() if state.meta_json else "{}"
        meta: Dict[str, Any] = {}
        try:
            meta = json.loads(meta_text)
        except json.JSONDecodeError:
            log.warning("Could not parse meta.json, report may be missing some metadata.")
            meta = {}

        unit = fin.get("unit", "")
        currency = fin.get("currency", "INR")
        periods = fin.get("periods", [])[:3]
        fin_data = fin.get("data", {})

        # ── Helpers ──────────────────────────────────────────────────────
        def _fmt(v: Any) -> str:
            if v is None:
                return "—"
            if isinstance(v, (int, float)):
                return f"{v:,.2f}"
            return str(v)

        def _pct(v: Any) -> str:
            if v is None:
                return "—"
            return f"{v:.2f}%"

        def _conf_badge(c: float) -> str:
            if c >= 0.85:
                return "🟢 High"
            elif c >= 0.65:
                return "🟡 Medium"
            return "🔴 Low"

        def _yoy(curr: Any, prev: Any) -> str:
            if curr is None or prev is None or prev == 0:
                return "—"
            change = ((curr - prev) / abs(prev)) * 100
            arrow = "▲" if change > 0 else ("▼" if change < 0 else "—")
            return f"{arrow}&nbsp;{abs(change):.1f}%"

        def _val(period: str, key: str) -> Any:
            entry = fin_data.get(period, {}).get(key)
            if isinstance(entry, dict):
                return entry.get("value")
            return None

        def _src(period: str, key: str) -> str:
            entry = fin_data.get(period, {}).get(key)
            if isinstance(entry, dict):
                pg = entry.get("source_page", "")
                return f"p.{pg}" if pg else entry.get("source_table", "—")
            return "—"

        def _conf(period: str, key: str) -> float:
            entry = fin_data.get(period, {}).get(key)
            if isinstance(entry, dict):
                return entry.get("confidence", 0)
            return 0

        # ── HTML table builder ───────────────────────────────────────────
        def _table(headers: list[str], rows: list[list[str]], aligns: list[str] | None = None) -> str:
            """Build an HTML table. aligns: list of 'left', 'right', 'center' per column."""
            if aligns is None:
                aligns = ["left"] * len(headers)
            t = ['<table>', '  <thead>', '    <tr>']
            for i, h in enumerate(headers):
                a = aligns[i] if i < len(aligns) else "left"
                t.append(f'      <th style="text-align:{a}">{h}</th>')
            t.extend(['    </tr>', '  </thead>', '  <tbody>'])
            for row in rows:
                t.append('    <tr>')
                for i, cell in enumerate(row):
                    a = aligns[i] if i < len(aligns) else "left"
                    t.append(f'      <td style="text-align:{a}">{cell}</td>')
                t.append('    </tr>')
            t.extend(['  </tbody>', '</table>'])
            return "\n".join(t)

        # ── Build report ─────────────────────────────────────────────────
        lines: list[str] = []
        L = lines.append

        # ━━ 1. Title & Header ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        L("# PRIME — Financial Analysis Report")
        L("")
        L(f"> **Company:** {company}  ")
        L(f"> **Report Date:** {ts}  ")
        L(f"> **Source:** `{pdf.name}`  ")
        L(f"> **Pages:** {meta.get('num_pages', '—')} &nbsp;|&nbsp; **Tables Extracted:** {meta.get('num_tables', '—')}  ")
        L(f"> **Currency / Unit:** {currency} · {unit}")
        L("")

        # ━━ 2. SEBI Disclaimer Banner ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        L("---")
        L("")
        L("> **⚖️ SEBI Compliance Notice**")
        L("> ")
        L("> This report is generated for **educational and informational purposes only**.")
        L("> It does **not** constitute investment advice, buy / sell recommendations,")
        L("> or target prices. Always consult a SEBI-registered advisor before acting.")
        L("")

        # ━━ 3. Executive Summary ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        L("---")
        L("")
        L("## 1. Executive Summary")
        L("")

        if periods:
            latest = periods[0]
            rev = _val(latest, "revenue_from_operations")
            pat = _val(latest, "profit_after_tax")
            ta  = _val(latest, "total_assets")
            te  = _val(latest, "total_equity")
            nm  = ratios.get("ratios", {}).get("net_margin_pct", {}).get(latest)
            roe = ratios.get("ratios", {}).get("roe_pct", {}).get(latest)

            L(f"For **{latest}**, {company} reported revenue of **{_fmt(rev)} {unit}** and a")
            L(f"net profit (PAT) of **{_fmt(pat)} {unit}**, translating to a net margin of **{_pct(nm)}**.")
            if ta and te:
                L(f"The balance sheet stood at **{_fmt(ta)} {unit}** in total assets backed by")
                L(f"**{_fmt(te)} {unit}** in shareholder equity, yielding an ROE of **{_pct(roe)}**.")
            L("")

            if len(periods) >= 2:
                prev = periods[1]
                rev_prev = _val(prev, "revenue_from_operations")
                pat_prev = _val(prev, "profit_after_tax")
                L(f"Compared to {prev}, revenue grew **{_yoy(rev, rev_prev)}** while PAT moved **{_yoy(pat, pat_prev)}**.")
                L("")
        else:
            L("*No financial periods could be detected.*")
            L("")

        # ━━ 4. Income Statement ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        L("---")
        L("")
        L("## 2. Income Statement (Profit & Loss)")
        L("")

        pnl_items = [
            ("Revenue from Operations",       "revenue_from_operations"),
            ("Other Income",                  "other_income"),
            ("<strong>Total Income</strong>",  "total_income"),
            ("EBITDA",                         "ebitda"),
            ("EBIT",                           "ebit"),
            ("Finance Costs",                  "finance_costs"),
            ("Depreciation",                   "depreciation"),
            ("<strong>Profit Before Tax</strong>", "profit_before_tax"),
            ("Tax Expense",                    "tax_expense"),
            ("<strong>Profit After Tax</strong>",  "profit_after_tax"),
        ]

        if periods and fin_data:
            headers = ["Line Item"] + periods
            aligns = ["left"] + ["right"] * len(periods)
            if len(periods) >= 2:
                headers.append("YoY Change")
                aligns.append("right")
            headers.append("Source")
            aligns.append("center")

            rows = []
            for label, key in pnl_items:
                vals = [_val(p, key) for p in periods]
                row = [label] + [_fmt(v) for v in vals]
                if len(periods) >= 2:
                    row.append(_yoy(vals[0], vals[1]))
                row.append(_src(periods[0], key))
                rows.append(row)

            L(_table(headers, rows, aligns))
            L("")
        else:
            L("*No income statement data available.*")
            L("")

        # ━━ 5. Balance Sheet ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        L("---")
        L("")
        L("## 3. Balance Sheet")
        L("")

        bs_items = [
            ("<strong>Total Assets</strong>",    "total_assets"),
            ("Current Assets",                   "current_assets"),
            ("<strong>Total Equity</strong>",     "total_equity"),
            ("Total Borrowings",                 "total_borrowings"),
            ("Current Liabilities",              "current_liabilities"),
        ]

        if periods and fin_data:
            headers = ["Line Item"] + periods
            aligns = ["left"] + ["right"] * len(periods)
            if len(periods) >= 2:
                headers.append("YoY Change")
                aligns.append("right")
            headers += ["Source", "Confidence"]
            aligns += ["center", "center"]

            rows = []
            for label, key in bs_items:
                vals = [_val(p, key) for p in periods]
                row = [label] + [_fmt(v) for v in vals]
                if len(periods) >= 2:
                    row.append(_yoy(vals[0], vals[1]))
                row.append(_src(periods[0], key))
                row.append(_conf_badge(_conf(periods[0], key)))
                rows.append(row)

            L(_table(headers, rows, aligns))
            L("")
        else:
            L("*No balance sheet data available.*")
            L("")

        # ━━ 6. Financial Ratios ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        L("---")
        L("")
        L("## 4. Financial Ratios")
        L("")

        ratio_defs = [
            ("net_margin_pct",   "Net Margin",        "%",  "PAT ÷ Revenue"),
            ("roe_pct",          "Return on Equity",   "%",  "PAT ÷ Total Equity"),
            ("roa_pct",          "Return on Assets",   "%",  "PAT ÷ Total Assets"),
            ("debt_to_equity",   "Debt / Equity",      "x",  "Borrowings ÷ Equity"),
            ("current_ratio",    "Current Ratio",      "x",  "Current Assets ÷ Current Liab."),
            ("interest_coverage","Interest Coverage",  "x",  "EBIT ÷ Finance Costs"),
        ]

        ratio_data = ratios.get("ratios", {})
        if ratio_data:
            headers = ["Ratio", "Formula"] + periods
            aligns = ["left", "left"] + ["right"] * len(periods)
            if len(periods) >= 2:
                headers.append("Δ")
                aligns.append("right")

            rows = []
            for rkey, rlabel, rsuf, rformula in ratio_defs:
                rd = ratio_data.get(rkey, {})
                row = [f"<strong>{rlabel}</strong>", rformula]
                rvals = []
                for p in periods:
                    v = rd.get(p)
                    rvals.append(v)
                    row.append(f"{v:.2f}{rsuf}" if v is not None else "—")
                if len(periods) >= 2:
                    if rvals[0] is not None and rvals[1] is not None:
                        row.append(_yoy(rvals[0], rvals[1]))
                    else:
                        row.append("—")
                rows.append(row)

            L(_table(headers, rows, aligns))
            L("")

            # Interpretation
            L("### Ratio Interpretation")
            L("")
            if periods:
                p0 = periods[0]
                nm_v = ratio_data.get("net_margin_pct", {}).get(p0)
                roe_v = ratio_data.get("roe_pct", {}).get(p0)
                roa_v = ratio_data.get("roa_pct", {}).get(p0)
                cr_v  = ratio_data.get("current_ratio", {}).get(p0)
                de_v  = ratio_data.get("debt_to_equity", {}).get(p0)

                if nm_v is not None:
                    qual = "strong" if nm_v > 15 else ("moderate" if nm_v > 8 else "thin")
                    L(f"- **Net Margin ({nm_v:.2f}%):** The company retains a {qual} share of revenue as net profit.")
                if roe_v is not None:
                    qual = "exceptionally high" if roe_v > 50 else ("healthy" if roe_v > 15 else "below average")
                    L(f"- **ROE ({roe_v:.2f}%):** Return on equity is {qual}, indicating {'efficient' if roe_v > 15 else 'potentially sub-optimal'} use of shareholder funds.")
                if roa_v is not None:
                    qual = "strong" if roa_v > 10 else ("adequate" if roa_v > 5 else "weak")
                    L(f"- **ROA ({roa_v:.2f}%):** Asset efficiency is {qual}.")
                if cr_v is not None:
                    qual = "comfortable" if cr_v > 1.5 else ("adequate" if cr_v >= 1.0 else "below 1 — short-term liabilities exceed current assets")
                    L(f"- **Current Ratio ({cr_v:.2f}x):** Liquidity position is {qual}.")
                if de_v is not None:
                    qual = "conservative" if de_v < 0.5 else ("moderate" if de_v < 1.5 else "elevated")
                    L(f"- **Debt/Equity ({de_v:.2f}x):** Leverage is {qual}.")
                else:
                    L("- **Debt/Equity:** Could not be computed — total borrowings data not available.")
                L("")
        else:
            L("*Ratios could not be computed due to missing data.*")
            L("")

        # ━━ 7. Year-on-Year Comparison ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        if len(periods) >= 2:
            L("---")
            L("")
            L("## 5. Year-on-Year Comparison")
            L("")

            yoy_items = [
                ("Revenue",       "revenue_from_operations"),
                ("PAT",           "profit_after_tax"),
                ("Total Assets",  "total_assets"),
                ("Total Equity",  "total_equity"),
                ("Net Margin %",  None),
            ]

            headers = ["Metric", periods[0], periods[1], "Change"]
            aligns = ["left", "right", "right", "right"]
            rows = []
            for label, key in yoy_items:
                if key:
                    v0 = _val(periods[0], key)
                    v1 = _val(periods[1], key)
                    rows.append([label, _fmt(v0), _fmt(v1), _yoy(v0, v1)])
                else:
                    v0 = ratio_data.get("net_margin_pct", {}).get(periods[0])
                    v1 = ratio_data.get("net_margin_pct", {}).get(periods[1])
                    rows.append([label, _pct(v0), _pct(v1), _yoy(v0, v1)])

            L(_table(headers, rows, aligns))
            L("")

        # ━━ 8. Data Quality & Risk Notes ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        L("---")
        L("")
        section_num = 6 if len(periods) >= 2 else 5
        L(f"## {section_num}. Data Quality & Risk Notes")
        L("")

        warnings_list = fin.get("warnings", [])
        quality_notes: list[str] = []

        if warnings_list:
            for w in warnings_list:
                quality_notes.append(f"⚠️ {w}")

        for p in periods:
            for key in ["total_assets", "total_equity"]:
                c = _conf(p, key)
                if 0 < c < 0.7:
                    quality_notes.append(f"⚠️ <code>{key}</code> for {p} has low extraction confidence ({c:.0%}). Sourced from text.md fallback — verify against original.")
            if _val(p, "ebitda") is None:
                quality_notes.append(f"ℹ️ EBITDA not available for {p} — not separately disclosed in the document.")

        if quality_notes:
            for note in quality_notes:
                L(f"- {note}")
        else:
            L("- ✅ No significant data quality issues detected.")

        L("")

        # ━━ 9. Source Traceability ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        L("---")
        L("")
        section_num += 1
        L(f"## {section_num}. Source Traceability")
        L("")
        L("Each extracted value is traced back to its source page and table for auditability.")
        L("")

        if periods and fin_data:
            all_keys = [
                "revenue_from_operations", "other_income", "total_income",
                "profit_before_tax", "tax_expense", "profit_after_tax",
                "total_assets", "total_equity", "total_borrowings",
                "current_assets", "current_liabilities",
            ]

            headers = ["Field", "Period", "Value", "Source Table", "Page", "Confidence"]
            aligns = ["left", "left", "right", "left", "center", "center"]
            rows = []
            for p in periods:
                for key in all_keys:
                    entry = fin_data.get(p, {}).get(key)
                    if isinstance(entry, dict) and entry.get("value") is not None:
                        rows.append([
                            key.replace("_", " ").title(),
                            p,
                            _fmt(entry["value"]),
                            f"<code>{entry.get('source_table', '—')}</code>",
                            str(entry.get("source_page", "—")),
                            _conf_badge(entry.get("confidence", 0)),
                        ])

            L(_table(headers, rows, aligns))
            L("")

        # ━━ 10. Extraction Metadata ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        L("---")
        L("")
        section_num += 1
        L(f"## {section_num}. Extraction Metadata")
        L("")

        meta_headers = ["Property", "Value"]
        meta_aligns = ["left", "left"]
        meta_rows = [
            ["Input PDF", f"<code>{meta.get('input_pdf', pdf.name)}</code>"],
            ["Output Directory", f"<code>{meta.get('out_dir', '—')}</code>"],
            ["Total Pages", str(meta.get("num_pages", "—"))],
            ["Tables Extracted", str(meta.get("num_tables", "—"))],
            ["Periods Detected", ", ".join(periods) if periods else "—"],
            ["Unit", unit or "—"],
            ["Report Generated", ts],
        ]
        L(_table(meta_headers, meta_rows, meta_aligns))
        L("")

        # ━━ 11. Disclaimer ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        L("---")
        L("")
        L("## Disclaimer")
        L("")
        L(f"**{DISCLAIMER}**")
        L("")
        L("This analysis is generated by **PRIME** (Processing Reports for Intelligence,")
        L("Metrics & Extraction). Numbers are extracted using heuristic pattern matching")
        L("and may contain errors. Always verify against the original source document")
        L("before making any decisions.")
        L("")
        L("---")
        L("*Report generated by PRIME v1.0*")

        # ── Plugin: on_report hook ────────────────────────────────────────
        registry = get_registry()
        if registry.loaded_count:
            # Pass ratios as _ratios key for plugins that want it
            plugin_state = dict(state.financials_data or {})
            plugin_state["_ratios"] = state.ratios_data or {}
            lines = registry.run_report_hooks(lines, plugin_state)

        report = "\n".join(lines) + "\n"
        out = reports / f"{pdf.stem}_report.md"
        out.write_text(report, encoding="utf-8")
        state.report_md = out

    def _step_generate_excel(self, state: AgentState) -> None:
        excels = state.inputs.excels_out_dir
        excels.mkdir(parents=True, exist_ok=True)

        out = excels / f"{state.inputs.pdf_path.stem}_model.xlsx"
        create_financial_model_workbook(
            out,
            state.inputs.company,
            financials=state.financials_data,
            ratios=state.ratios_data,
        )
        state.excel_xlsx = out