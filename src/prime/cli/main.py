"""PRIME CLI - Typer-based command line interface."""
from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

from prime.agent.controller import AgentController
from prime.agent.state import AgentConfig, AgentInputs, AgentState
from prime.cli.banner import print_banner
from prime.core.logging import setup_logging
from prime.tools.pdf_tools import parse_pdf

setup_logging()
console = Console()

app = typer.Typer(
    name="prime",
    help="PRIME - Processing Reports for Intelligence, Metrics & Extraction",
    add_completion=False,
    invoke_without_command=True,
)


@app.callback()
def main(ctx: typer.Context):
    """Show banner on invocation."""
    print_banner()
    if ctx.invoked_subcommand is None:
        raise typer.Exit()


@app.command("chat")
def chat(
    model: str = typer.Option("qwen2.5:3b", help="Ollama model to use"),
):
    """Interactive chat with PRIME (requires Ollama running locally)."""
    from prime.llm.ollama_client import ollama_chat_stream, OllamaError
    from prime.llm.prompt_builder import load_skills, build_system_prompt
    from prime.llm.skill_router import select_skill_files
    from prime.agent.guardrails import evaluate_user_prompt, ensure_disclaimer
    
    console.print("[bold cyan]PRIME Chat[/] - Type 'quit' or 'exit' to end")
    console.print(f"[dim]Using model: {model}[/]")
    console.print("[dim]SEBI guardrails active. Educational only.[/]")
    console.print()
    
    # Build system prompt with skills
    base_system = """You are PRIME, a Processing Reports for Intelligence, Metrics & Extraction agent.
You help analyze Indian company annual reports and financial statements.
You are SEBI-safe: you never give buy/sell recommendations, target prices, or portfolio advice.
You provide educational insights only.
Always cite sources when possible and include a disclaimer."""
    
    skills_dir = Path("skills")
    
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
):
    """Extract text and tables from a PDF."""
    with console.status("[bold cyan]Extracting PDF...[/]", spinner="dots") as status:
        res = parse_pdf(input, Path("data/outputs/extracts") / input.stem)
    
    console.print(f"[green]✓[/] Extracted to: {res.out_dir}")
    console.print(f"[green]✓[/] Pages: {res.num_pages}, Tables: {res.num_tables}")


@app.command("analyze-pdf")
def analyze_pdf(
    input: Path = typer.Argument(..., help="Path to PDF file"),
    company: str = typer.Option("", help="Company name"),
    excel: bool = typer.Option(False, "--excel", help="Generate Excel output"),
):
    """Full analysis pipeline: extract, structure, report, Excel."""
    state = AgentState(
        inputs=AgentInputs(
            pdf_path=input,
            company=company or None,
        ),
        config=AgentConfig(generate_excel=excel),
    )

    # Run with progress indicator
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
        step_progress = 100 // total_steps
        
        for i, step in enumerate(state.plan):
            progress.update(task, description=f"[{i+1}/{total_steps}] {step.note}...")
            controller._execute_step(step, state)
            progress.update(task, advance=step_progress)
        
        progress.update(task, completed=100, description="Done!")
    
    # Final output
    console.print()
    console.print("[bold green]✓ Analysis Complete[/]")
    console.print(f"  [dim]Extract:[/] {state.extract_dir}")
    console.print(f"  [dim]Report:[/]  {state.report_md}")
    if state.excel_xlsx:
        console.print(f"  [dim]Excel:[/]   {state.excel_xlsx}")


if __name__ == "__main__":
    app()
