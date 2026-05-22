"""PRIME CLI - Typer-based command line interface."""
from __future__ import annotations

from pathlib import Path
from typing import List, Optional
from datetime import datetime, timezone

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

from prime.agent.controller import AgentController
from prime.agent.state import AgentConfig, AgentInputs, AgentState
from prime.cli.banner import print_banner
from prime.core.logging import setup_logging
from prime.tools.pdf_tools import parse_pdf
from prime.tools.sheets_tools import export_financials_to_sheets
from prime.tools.financials_tools import _sort_key_fy_quarter, normalize_period
import json
import re
from typing import Dict

setup_logging()
console = Console()

app = typer.Typer(
    name="prime",
    help="PRIME - Processing Reports for Intelligence, Metrics & Extraction",
    add_completion=False,
    invoke_without_command=True,
)


@app.callback()
def main(
    ctx: typer.Context,
    show_banner: bool = typer.Option(
        False, "--banner", help="Re-show the PRIME banner.", is_eager=True, hidden=True
    ),
):
    """Show banner on first run only."""
    if show_banner:
        print_banner(force=True)
        raise typer.Exit()
    print_banner()
    if ctx.invoked_subcommand is None:
        raise typer.Exit()


@app.command("chat")
def chat(
    model: str = typer.Option(None, help="Ollama model to use"),
):
    """Interactive chat with PRIME (requires Ollama running locally)."""
    from prime.llm.ollama_client import ollama_chat_stream, OllamaError, DEFAULT_MODEL
    from prime.llm.prompt_builder import load_skills, build_system_prompt, DEFAULT_SKILLS_DIR
    from prime.llm.skill_router import select_skill_files
    from prime.agent.guardrails import evaluate_user_prompt, ensure_disclaimer
    
    console.print("[bold cyan]PRIME Chat[/] - Type 'quit' or 'exit' to end")
    model = model or DEFAULT_MODEL
    console.print(f"[dim]Using model: {model}[/]")
    console.print("[dim]seBI guardrails active. Educational only.[/]")
    console.print()
    
    # Build system prompt with skills
    base_system = """You are PRIME, a Processing Reports for Intelligence, Metrics & Extraction agent.
You help analyze Indian company annual reports and financial statements.
You are SEBI-safe: you never give buy/sell recommendations, target prices, or portfolio advice.
You provide educational insights only.
Always cite sources when possible and include a disclaimer."""
    
    skills_dir = DEFAULT_SKILLS_DIR
    
    # Initial system prompt with core skills only
    core_files = select_skill_files("")
    _, initial_skills_text = load_skills(skills_dir, include_globs=[f"{f}" for f in core_files])
    system_prompt = build_system_prompt(base_system, initial_skills_text)
    
    messages = [{"role": "system", "content": system_prompt}]
    
    while True:
        try:
            user_input = console.input("[bold green]You:[/] ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Goodbye![/]")
            break
        
        if not user_input:
            continue
        
        if user_input.lower() in ("quit", "exit", "q"):
            console.print("[dim]Goodbye![/]")
            break
        
        # Check guardrails
        decision = evaluate_user_prompt(user_input)
        if not decision.allowed:
            console.print(f"[yellow]⚠ {decision.refusal_message}[/]")
            continue
        
        # Route skills based on user query and rebuild system prompt
        routed_files = select_skill_files(user_input)
        _, routed_skills_text = load_skills(skills_dir, include_globs=[f"{f}" for f in routed_files])
        routed_system_prompt = build_system_prompt(base_system, routed_skills_text)
        messages[0] = {"role": "system", "content": routed_system_prompt}
        
        messages.append({"role": "user", "content": user_input})
        
        try:
            console.print("[bold blue]PRIME:[/] ", end="")
            full_response = ""
            for token in ollama_chat_stream(messages, model=model):
                console.print(token, end="", highlight=False)
                full_response += token
            console.print()  # newline after streaming finishes
            
            if not full_response.strip():
                console.print("[red]Error: Empty response from model.[/]")
                messages.pop()
                continue
            
            # Ensure disclaimer
            full_response = ensure_disclaimer(full_response)
            
            messages.append({"role": "assistant", "content": full_response})
            console.print()
            
        except OllamaError as e:
            console.print(f"[red]Error: {e}[/]")
            console.print("[dim]Make sure Ollama is running: ollama serve[/]")
            messages.pop()  # Remove failed user message


@app.command("parse-pdf")
def parse_pdf_cmd(
    input: Path = typer.Argument(..., help="Path to PDF file"),
    ocr: bool = typer.Option(False, "--ocr", help="Use OCR as a fallback for scanned PDFs. Requires `pip install prime[ocr]`"),
):
    """Extract text and tables from a PDF."""
    with console.status("[bold cyan]Extracting PDF...[/]", spinner="dots") as status:
        res = parse_pdf(input, Path("data/outputs/extracts") / input.stem, use_ocr=ocr)

    console.print(f"[green]✓[/] Extracted to: {res.out_dir}")
    console.print(f"[green]✓[/] Pages: {res.num_pages}, Tables: {res.num_tables}")


@app.command("export-sheets")
def export_sheets_cmd(
    financials_json: Path = typer.Argument(..., help="Path to financials.json"),
    ratios_json: Path = typer.Argument(..., help="Path to ratios.json"),
    sheet_id: str = typer.Option("", help="Google Sheet ID"),
    credentials: str = typer.Option("", help="Credentials file path or JSON string"),
):
    """Export financials and ratios to Google Sheets."""
    fin = json.loads(financials_json.read_text(encoding="utf-8"))
    ratios = json.loads(ratios_json.read_text(encoding="utf-8"))

    export_financials_to_sheets(
        fin,
        ratios,
        sheet_id=sheet_id or None,
        credentials=credentials or None,
    )

    console.print("[bold green]✓[/] Exported to Google Sheets")


@app.command("analyze-pdf")
def analyze_pdf(
    input: Path = typer.Argument(..., help="Path to PDF file"),
    company: str = typer.Option("", help="Company name"),
    excel: bool = typer.Option(False, "--excel", help="Generate Excel output"),
    ocr: bool = typer.Option(False, "--ocr", help="Use OCR as a fallback for scanned PDFs. Requires `pip install prime[ocr]`"),
    format: str = typer.Option("", "--format", help="Report format: indian|us_sec|ifrs (auto-detected if omitted)"),
):
    """Full analysis pipeline: extract, structure, report, Excel."""
    state = _run_analysis(input, company or None, excel, ocr, format or None)
    _print_analysis_result(state)


@app.command("analyze-batch")
def analyze_batch(
    inputs: List[Path] = typer.Argument(..., help="Paths to PDF files"),
    company: str = typer.Option("", help="Company name (applies to all)"),
    excel: bool = typer.Option(False, "--excel", help="Generate Excel output"),
    ocr: bool = typer.Option(False, "--ocr", help="Use OCR as a fallback for scanned PDFs. Requires `pip install prime[ocr]`"),
    format: str = typer.Option("", "--format", help="Report format: indian|us_sec|ifrs (auto-detected if omitted)"),
):
    """Batch analysis pipeline for multiple PDFs."""
    if not inputs:
        raise typer.Exit(code=1)

    summaries = []
    for idx, input_path in enumerate(inputs, start=1):
        console.print(f"[bold cyan]({idx}/{len(inputs)})[/] {input_path}")
        try:
            state = _run_analysis(input_path, company or None, excel, ocr, format or None)
            _print_analysis_result(state)
            summaries.append(_summarize_financials(state, input_path))
        except Exception as exc:
            console.print(f"[red]Error:[/] {exc}")

    if summaries:
        _write_batch_summary(summaries)


@app.command("analyze-trends")
def analyze_trends(
    inputs: List[Path] = typer.Argument(..., help="Paths to PDF files for trend analysis"),
    excel: bool = typer.Option(False, "--excel", help="Generate Excel output for each report"),
    ocr: bool = typer.Option(False, "--ocr", help="Use OCR as a fallback for scanned PDFs"),
    format: str = typer.Option("", "--format", help="Report format: indian|us_sec|ifrs (auto-detected if omitted)"),
):
    """
    Analyze multiple reports to generate multi-year trend summaries for each company.
    """
    if not inputs:
        console.print("[red]No input files provided.[/]")
        raise typer.Exit(code=1)

    # Group reports by company
    company_reports: Dict[str, List[AgentState]] = {}

    for idx, input_path in enumerate(inputs, start=1):
        console.print(f"[bold cyan]({idx}/{len(inputs)}) Processing:[/] {input_path.name}")
        try:
            # Run analysis without a pre-defined company to let it be detected
            state = _run_analysis(input_path, None, excel, ocr, format or None)
            _print_analysis_result(state)
            
            company_name = state.financials_data.get("company") if state.financials_data else "Unknown"
            if not company_name:
                company_name = "Unknown"

            if company_name not in company_reports:
                company_reports[company_name] = []
            company_reports[company_name].append(state)

        except Exception as exc:
            console.print(f"[red]Error processing {input_path.name}:[/] {exc}")

    if not company_reports:
        console.print("[yellow]Could not generate any trend reports.[/]")
        raise typer.Exit()

    # Generate a trend report for each company
    for company, states in company_reports.items():
        if company == "Unknown":
            console.print("[yellow]Skipping trend report for reports with an unknown company name.[/]")
            continue
        
        console.print(f"\n[bold green]Generating trend report for:[/] {company}")
        # Sort states by period to ensure chronological processing
        sorted_states = sorted(states, key=lambda s: _sort_key_fy_quarter(s.financials_data.get("periods", [""])[0]), reverse=True)
        _write_trend_summary(company, sorted_states)


def _write_trend_summary(company: str, states: List[AgentState]):
    """Writes a markdown file with a multi-year trend summary for a single company."""
    reports_dir = Path("data/outputs/reports")
    reports_dir.mkdir(parents=True, exist_ok=True)

    ts = datetime.now(timezone.utc).strftime("%d %B %Y, %H:%M UTC")
    
    # Sanitize company name for filename
    safe_company_name = re.sub(r'[^a-zA-Z0-9_.-]', '', company.replace(' ', '_'))
    out_path = reports_dir / f"TREND_{safe_company_name}.md"

    lines = [
        f"# PRIME — Trend Analysis for {company}",
        f"> Generated: {ts}",
        ""
    ]

    # Gather all data points across all years from all reports
    key_metrics = [
        "revenue_from_operations", "profit_after_tax", "ebitda",
        "total_assets", "total_equity", "total_borrowings"
    ]
    all_periods_data: Dict[str, Dict[str, Optional[float]]] = {}

    for state in states:
        fin_data = state.financials_data
        if not fin_data:
            continue
        
        for period, period_data in fin_data.get("data", {}).items():
            norm_period = normalize_period(period)
            if norm_period not in all_periods_data:
                all_periods_data[norm_period] = {k: None for k in key_metrics}
            
            for metric in key_metrics:
                value_obj = period_data.get(metric)
                if value_obj and isinstance(value_obj, dict) and value_obj.get("value") is not None:
                    all_periods_data[norm_period][metric] = value_obj["value"]

    if not all_periods_data:
        lines.append("Could not find any financial data to create a trend report.")
        out_path.write_text("\n".join(lines), encoding="utf-8")
        console.print(f"[yellow]No data for trend report:[/] {out_path}")
        return

    sorted_periods = sorted(all_periods_data.keys(), key=_sort_key_fy_quarter, reverse=True)

    # Build header
    header = "| Metric | " + " | ".join(sorted_periods) + " |"
    separator = "|---|" + "---:|" * len(sorted_periods)
    lines.extend([header, separator])

    def _fmt(v: Optional[float]) -> str:
        return f"{v:,.2f}" if isinstance(v, (int, float)) else "—"

    # Build rows
    for metric in key_metrics:
        row_name = metric.replace('_', ' ').title()
        row_values = [_fmt(all_periods_data.get(p, {}).get(metric)) for p in sorted_periods]
        lines.append(f"| **{row_name}** | " + " | ".join(row_values) + " |")

    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    console.print(f"[bold green]✓ Trend summary created:[/] {out_path}")


def _summarize_financials(state: AgentState, input_path: Path) -> dict:
    fin = state.financials_data or {}
    raw_periods = fin.get("periods", [])
    
    if not raw_periods:
        latest_period = "—"
    else:
        # Sort and pick the most recent period
        sorted_periods = sorted(raw_periods, key=_sort_key_fy_quarter, reverse=True)
        latest_period = normalize_period(sorted_periods[0])

    data = fin.get("data", {})

    def _val(period_key: str, metric_key: str) -> Optional[float]:
        # Find the original raw period string that corresponds to the normalized key
        raw_period = ""
        for p in raw_periods:
            if normalize_period(p) == period_key:
                raw_period = p
                break
        if not raw_period:
            return None

        entry = data.get(raw_period, {}).get(metric_key)
        if isinstance(entry, dict):
            return entry.get("value")
        return None

    return {
        "pdf": input_path.name,
        "period": latest_period,
        "revenue": _val(latest_period, "revenue_from_operations"),
        "pat": _val(latest_period, "profit_after_tax"),
        "assets": _val(latest_period, "total_assets"),
        "equity": _val(latest_period, "total_equity"),
    }


def _write_batch_summary(rows: List[dict]) -> None:
    reports_dir = Path("data/outputs/reports")
    reports_dir.mkdir(parents=True, exist_ok=True)

    ts = datetime.now(timezone.utc).strftime("%d %B %Y, %H:%M UTC")
    lines = ["# PRIME — Batch Summary", "", f"> Generated: {ts}", "", "| PDF | Latest Period | Revenue | PAT | Total Assets | Total Equity |", "|---|---|---:|---:|---:|---:|"]

    def _fmt(v: Optional[float]) -> str:
        return f"{v:,.2f}" if isinstance(v, (int, float)) else "—"
    
    # Sort rows by period (most recent first)
    sorted_rows = sorted(rows, key=lambda r: _sort_key_fy_quarter(r.get("period", "")), reverse=True)

    for row in sorted_rows:
        lines.append(
            "| {pdf} | {period} | {revenue} | {pat} | {assets} | {equity} |".format(
                pdf=row.get("pdf", "—"),
                period=row.get("period", "—"),
                revenue=_fmt(row.get("revenue")),
                pat=_fmt(row.get("pat")),
                assets=_fmt(row.get("assets")),
                equity=_fmt(row.get("equity")),
            )
        )

    out = reports_dir / "batch_summary.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    console.print(f"[bold green]✓ Batch summary:[/] {out}")


def _run_analysis(input_path: Path, company: Optional[str], excel: bool, ocr: bool, report_format: Optional[str] = None) -> AgentState:
    state = AgentState(
        inputs=AgentInputs(
            pdf_path=input_path,
            company=company or None,
        ),
        config=AgentConfig(generate_excel=excel, use_ocr=ocr, report_format=report_format or None),
    )

    with Progress(
        SpinnerColumn(),
        TextColumn("[bold cyan]{task.description}[/]"),
        BarColumn(),
        TaskProgressColumn(),
        console=console,
        transient=True,
    ) as progress:
        task = progress.add_task("Analyzing PDF...", total=100)

        controller = AgentController()
        controller.build_plan(state)

        total_steps = len(state.plan)
        step_progress = 100 // total_steps if total_steps else 100

        for i, step in enumerate(state.plan):
            progress.update(task, description=f"[{i+1}/{total_steps}] {step.note}...")
            controller._execute_step(step, state)
            progress.update(task, advance=step_progress)

        progress.update(task, completed=100, description="Done!")

    return state


def _print_analysis_result(state: AgentState) -> None:
    console.print()
    console.print("[bold green]✓ Analysis Complete[/]")
    console.print(f"  [dim]Extract:[/] {state.extract_dir}")
    console.print(f"  [dim]Report:[/]  {state.report_md}")
    if state.excel_xlsx:
        console.print(f"  [dim]Excel:[/]   {state.excel_xlsx}")


@app.command("annotate-pdf")
def annotate_pdf_cmd(
    input: Path = typer.Argument(..., help="Path to original PDF file"),
    extract_dir: Optional[Path] = typer.Option(
        None, "--extract-dir", "-e",
        help="Extract directory with financials.json (default: data/outputs/extracts/<stem>)",
    ),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o",
        help="Output path for annotated PDF (default: <extract_dir>/<stem>_annotated.pdf)",
    ),
):
    """
    Generate an annotated PDF that highlights every extracted financial value
    in colour-coded boxes with provenance tooltips.

    Run `analyze-pdf` first to produce the extract directory.
    """
    from prime.tools.annotation_tools import annotate_pdf

    resolved_extract = extract_dir or (Path("data/outputs/extracts") / input.stem)
    if not resolved_extract.exists():
        console.print(f"[red]Extract directory not found:[/] {resolved_extract}")
        console.print("[dim]Tip: run `prime analyze-pdf <PDF>` first.[/]")
        raise typer.Exit(code=1)

    with console.status("[bold cyan]Annotating PDF…[/]", spinner="dots"):
        out_path = annotate_pdf(input, resolved_extract, output)

    console.print(f"[bold green]✓ Annotated PDF:[/] {out_path}")


@app.command("ask-report")
def ask_report_cmd(
    question: str = typer.Argument(..., help="Natural language question about the report"),
    extract_dir: Path = typer.Argument(..., help="Path to extract directory (contains text.md)"),
    model: str = typer.Option("", help="Ollama model to use for answering"),
    embed_model: str = typer.Option("nomic-embed-text", help="Ollama embedding model"),
    rebuild_index: bool = typer.Option(False, "--rebuild", help="Force rebuild the RAG index"),
):
    """
    Ask a natural language question about an extracted annual report.

    Uses RAG (Retrieval-Augmented Generation): chunks the report text,
    embeds it via Ollama, retrieves relevant passages, and generates an answer.

    Prerequisites:
      1. Run `prime analyze-pdf` (or `prime parse-pdf`) to produce the extract dir.
      2. Have Ollama running with an embedding model:  ollama pull nomic-embed-text
         and a chat model:  ollama pull qwen2.5:3b  (or whichever PRIME_MODEL is set to)
    """
    from prime.tools.rag_tools import build_rag_index, query_rag
    from prime.llm.ollama_client import DEFAULT_MODEL

    if not extract_dir.exists():
        console.print(f"[red]Extract directory not found:[/] {extract_dir}")
        raise typer.Exit(code=1)

    with console.status("[bold cyan]Building / loading RAG index…[/]", spinner="dots"):
        try:
            index = build_rag_index(
                extract_dir,
                embed_model=embed_model,
                force_rebuild=rebuild_index,
            )
        except (FileNotFoundError, RuntimeError, ValueError) as e:
            console.print(f"[red]Index build failed:[/] {e}")
            raise typer.Exit(code=1)

    console.print(f"[dim]Index ready ({len(index.chunks)} chunks).[/]")
    console.print()

    financials_json = extract_dir / "financials.json"
    chat_model = model or DEFAULT_MODEL

    with console.status("[bold cyan]Generating answer…[/]", spinner="dots"):
        answer = query_rag(
            index,
            question,
            financials_json=financials_json if financials_json.exists() else None,
            model=chat_model,
        )

    console.print("[bold blue]PRIME:[/]")
    console.print(answer)


@app.command("list-plugins")
def list_plugins_cmd():
    """Show all loaded plugins from skills/user_custom/."""
    from prime.plugins.loader import get_registry
    registry = get_registry(force_reload=True)
    if not registry.loaded_count:
        console.print("[yellow]No plugins loaded.[/]")
        console.print("[dim]Add *.py files to skills/user_custom/ to create plugins.[/]")
        return
    console.print(f"[bold green]{registry.loaded_count} plugin(s) loaded:[/]")
    for f in registry.loaded_files:
        console.print(f"  • {f}")


if __name__ == "__main__":
    app()
