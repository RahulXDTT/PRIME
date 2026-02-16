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
from prime.tools.financials_tools import build_financials, save_financials, load_financials, load_ratios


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
        pdf = state.inputs.pdf_path.resolve()
        out = state.inputs.extracts_out_dir or Path("data/outputs/extracts") / pdf.stem
        res = parse_pdf(pdf, out)

        state.extract_dir = res.out_dir
        state.text_md = res.text_path
        state.tables_dir = res.tables_dir
        state.meta_json = res.meta_path

    def _step_structure_financials(self, state: AgentState) -> None:
        """Extract structured financials from tables."""
        if not state.extract_dir:
            return

        financials, ratios, tables_index = build_financials(
            state.extract_dir,
            company=state.inputs.company,
        )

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
        """Generate a meaningful report using extracted financials."""
        reports = state.inputs.reports_out_dir
        reports.mkdir(parents=True, exist_ok=True)

        ts = datetime.now(timezone.utc).isoformat()
        pdf = state.inputs.pdf_path
        company = state.inputs.company or "N/A"

        # Build report sections
        sections = []

        # 1. Header
        sections.append(f"""# PRIME Financial Analysis Report

**Company:** {company}  
**Generated:** {ts}  
**Source PDF:** `{pdf.name}`

---

## SEBI Compliance Notice

{DISCLAIMER}

This report is generated for educational and informational purposes only. 
It does not constitute investment advice, buy/sell recommendations, or target prices.

---
""")

        # 2. Key Financial Numbers
        sections.append("## Key Financial Numbers\n")
        
        fin = state.financials_data
        if fin and fin.get("data"):
            unit = fin.get("unit", "unit_not_specified")
            sections.append(f"**Currency:** {fin.get('currency', 'INR')}  \n")
            sections.append(f"**Unit:** {unit}\n\n")
            
            for period in fin.get("periods", [])[:3]:  # Show up to 3 periods
                pdata = fin["data"].get(period, {})
                sections.append(f"### {period}\n\n")
                sections.append("| Metric | Value | Source |\n")
                sections.append("|--------|-------|--------|\n")
                
                metrics = [
                    ("Revenue from Operations", "revenue_from_operations"),
                    ("Other Income", "other_income"),
                    ("Total Income", "total_income"),
                    ("EBITDA", "ebitda"),
                    ("Finance Costs", "finance_costs"),
                    ("Profit Before Tax", "profit_before_tax"),
                    ("Profit After Tax (PAT)", "profit_after_tax"),
                    ("Total Assets", "total_assets"),
                    ("Total Equity", "total_equity"),
                    ("Total Borrowings", "total_borrowings"),
                ]
                
                for label, key in metrics:
                    val = pdata.get(key)
                    if val:
                        v = val.get("value")
                        raw = val.get("raw_text", "")
                        src = f"Page {val.get('source_page', '?')}"
                        conf = val.get("confidence", 0)
                        conf_str = "⚠️" if conf < 0.7 else ""
                        if v is not None:
                            sections.append(f"| {label} | {v:,.2f} ({raw}) {conf_str} | {src} |\n")
                
                sections.append("\n")
        else:
            sections.append("*No financial data could be extracted from the tables.*\n\n")

        # 3. Computed Ratios
        sections.append("## Financial Ratios\n\n")
        
        ratios = state.ratios_data
        if ratios and ratios.get("ratios"):
            sections.append("| Ratio | " + " | ".join(ratios.get("periods", [])[:3]) + " |\n")
            sections.append("|-------|" + "|".join(["-------"] * min(3, len(ratios.get("periods", [])))) + "|\n")
            
            ratio_labels = {
                "net_margin_pct": "Net Margin (%)",
                "roe_pct": "ROE (%)",
                "roa_pct": "ROA (%)",
                "debt_to_equity": "Debt/Equity",
                "current_ratio": "Current Ratio",
                "interest_coverage": "Interest Coverage",
            }
            
            for ratio_key, label in ratio_labels.items():
                ratio_data = ratios["ratios"].get(ratio_key, {})
                vals = []
                for period in ratios.get("periods", [])[:3]:
                    v = ratio_data.get(period)
                    vals.append(f"{v:.2f}" if v is not None else "-")
                sections.append(f"| {label} | " + " | ".join(vals) + " |\n")
            
            sections.append("\n")
        else:
            sections.append("*Ratios could not be computed due to missing data.*\n\n")

        # 4. Risk Notes / Warnings
        sections.append("## Risk Notes & Data Quality\n\n")
        
        if fin and fin.get("warnings"):
            for warning in fin["warnings"]:
                sections.append(f"- ⚠️ {warning}\n")
        else:
            sections.append("- No significant data quality issues detected.\n")
        
        sections.append("\n")

        # 5. Extraction Metadata (appendix)
        sections.append("---\n\n## Appendix: Extraction Metadata\n\n")
        sections.append("```json\n")
        meta = state.meta_json.read_text() if state.meta_json else "{}"
        sections.append(meta)
        sections.append("\n```\n\n")

        # 6. Final Disclaimer
        sections.append(f"""---

## Disclaimer

{DISCLAIMER}

This analysis is generated by PRIME (Processing Reports for Intelligence, Metrics & Extraction).
Numbers are extracted using heuristic pattern matching and may contain errors.
Always verify against the original source document before making any decisions.
""")

        report = "".join(sections)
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