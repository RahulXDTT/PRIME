# PRIME — Processing Reports for Intelligence, Metrics & Extraction

An offline-first, SEBI-safe financial analysis agent for Indian company annual reports.

## Features

- **PDF Extraction** — Extract text and tables from annual report PDFs using PyMuPDF + pdfplumber
- **Structured Financials** — Heuristic + LLM-assisted extraction of P&L, balance sheet, and cash flow line items
- **Ratio Computation** — Automatic calculation of ROE, ROA, D/E, margins, and more
- **Report Generation** — Markdown reports with provenance, sources, and SEBI disclaimers
- **Excel Models** — Auto-generated `.xlsx` workbooks with Inputs, Ratios, and Summary sheets
- **SEBI Guardrails** — Refuses buy/sell/hold recommendations, target prices, and portfolio advice
- **Skill Router** — Context-aware loading of skill documents for efficient LLM usage
- **Sandbox Execution** — Docker-based sandboxed Python execution for analysis scripts

## Quickstart

```bash
# Clone & install
git clone https://github.com/yourorg/prime.git
cd prime
python -m venv .venv
source .venv/bin/activate
pip install -e .

# Analyze a PDF
prime analyze-pdf path/to/annual_report.pdf --company "Company Name" --excel

# Extract only
prime parse-pdf path/to/annual_report.pdf

# Interactive chat (requires Ollama running)
prime chat --model qwen2.5:3b

# Export to Google Sheets (optional dependency)
pip install -e ".[sheets]"
prime export-sheets data/outputs/extracts/<report>/financials.json \
	data/outputs/extracts/<report>/ratios.json --sheet-id "<SHEET_ID>"
```

## Requirements

- Python 3.10+
- [Ollama](https://ollama.ai/) (for chat and LLM-assisted extraction)
- Docker (optional, for sandbox execution)

## Project Structure

```
src/prime/
├── agent/          # Controller, state management, guardrails
├── cli/            # Typer-based CLI (banner, commands)
├── core/           # Logging, Pydantic schemas, shared utilities
├── llm/            # Ollama client, prompt builder, skill router, LLM extraction
├── tools/          # PDF parsing, financials extraction, Excel generation, sandbox
└── utils/          # (reserved for future utilities)

skills/             # Markdown skill documents loaded into LLM context
├── analysis_templates/   # Ratio definitions, report format, Excel schema
├── indian_context/       # Ind AS rules, unit normalization, SEBI compliance
└── user_custom/          # Drop-in custom skills (auto-discovered)

data/outputs/       # Generated outputs
├── extracts/       # Per-PDF extraction results (text, tables, JSON)
├── reports/        # Markdown analysis reports
└── excels/         # Generated Excel workbooks
```

## Configuration

Copy `.env.example` to `.env` and adjust:

```bash
cp .env.example .env
```

Key environment variables:
- `OLLAMA_BASE_URL` — Ollama server URL (default: `http://localhost:11434`)
- `PRIME_MODEL` — Default LLM model (default: `qwen2.5:3b`)
- `PRIME_LOG_LEVEL` — Logging level: DEBUG, INFO, WARNING, ERROR (default: `INFO`)
- `PRIME_SKILLS_DIR` — Skills directory path (default: `skills`)
- `PRIME_SHEETS_ID` — Default Google Sheet ID (optional)
- `PRIME_SHEETS_CREDENTIALS` — Service account credentials (file path or JSON)

## Running Tests

```bash
pip install pytest
pytest tests/ -v
```

## SEBI Compliance

PRIME is designed to be SEBI-safe:
- Never provides buy/sell/hold recommendations
- No target prices, stop losses, or portfolio advice
- All outputs carry mandatory educational disclaimers
- Guardrails are enforced at both prompt and response level

## License

MIT License — see [LICENSE](LICENSE) for details.

source .venv/bin/activate 