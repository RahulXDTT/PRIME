# PRIME — Processing Reports for Intelligence, Metrics & Extraction

An offline-first, SEBI-safe financial analysis agent for Indian company annual reports.  
Extracts financials from PDF annual reports, computes ratios, generates structured reports, Excel models, annotated PDFs, and supports RAG-based Q&A — all running entirely on local LLMs via Ollama.

---

## Features

- **PDF Extraction** — Extract text and tables from annual report PDFs using PyMuPDF + pdfplumber
- **Structured Financials** — Heuristic + LLM-assisted extraction of P&L, balance sheet, and cash flow line items
- **Ratio Computation** — Automatic calculation of ROE, ROA, D/E, net margin, current ratio, and more
- **Report Generation** — Markdown reports with provenance, source page citations, and SEBI disclaimers
- **Excel Models** — Auto-generated `.xlsx` workbooks with Inputs, Ratios, and Summary sheets
- **Annotated PDFs** — Colour-coded bounding boxes directly on the source PDF with provenance tooltips
- **RAG Q&A** — Ask natural language questions about any extracted report using Ollama embeddings
- **SEBI Guardrails** — Refuses buy/sell/hold recommendations, target prices, and portfolio advice
- **Plugin System** — Drop-in Python plugins in `skills/user_custom/` for custom ratio hooks
- **Sandbox Execution** — Docker-based sandboxed Python execution for analysis scripts
- **Streamlit Dashboard** — Interactive web UI for upload, analysis, and exploration

---

## Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Python | 3.10+ | Use a virtual environment |
| [Ollama](https://ollama.ai/) | Latest | Required for LLM extraction, RAG, and chat |
| Docker | Optional | Only needed for sandbox execution (`prime analyze-pdf --sandbox`) |

### Ollama Models Required

```bash
# Chat + LLM-assisted extraction (primary model)
ollama pull qwen2.5:3b

# Embeddings — required ONLY for `prime ask-report` (RAG Q&A)
ollama pull nomic-embed-text
```

> **Important:** Make sure Ollama is running before using any command that calls the LLM.
> Start it with: `ollama serve` (or it may already be running as a system service).
> Verify: `curl http://localhost:11434/api/tags`

---

## Installation

```bash
# 1. Clone the repository
git clone https://github.com/RahulXDTT/PRIME.git
cd prime

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate          # Linux / macOS
# .venv\Scripts\activate           # Windows

# 3. Install the package with all dependencies
pip install -e ".[all]"

# Verify the CLI is working
prime --help
```

> **Do NOT** install into the system Python (`pip install` without a venv) on Arch/Ubuntu — it will fail with `externally-managed-environment`. Always use a `.venv`.

---

## CLI Commands

### 1. `parse-pdf` — Extract text and tables from a PDF

```bash
prime parse-pdf path/to/annual_report.pdf
```

- Extracts all text and tables into `data/outputs/extracts/<report_name>/`
- Outputs: `text.md`, `tables/*.csv`, `tables_index.json`, `meta.json`
- Uses a content-hash cache — re-running on the same file is instant
- Add `--ocr` for scanned/image-based PDFs (requires `pip install -e ".[ocr]"` and `tesseract`)

---

### 2. `analyze-pdf` — Full pipeline: extract → structure → ratios → report → Excel

```bash
prime analyze-pdf path/to/annual_report.pdf \
  --company "Company Name" \
  --excel \
  --format indian
```

**Options:**

| Flag | Description |
|---|---|
| `--company TEXT` | Company name embedded in the report |
| `--excel` | Generate an Excel workbook in `data/outputs/excels/` |
| `--format TEXT` | Report format: `indian` \| `us_sec` \| `ifrs` — auto-detected if omitted |
| `--ocr` | Enable OCR fallback for scanned PDFs |

**What it produces:**
- `data/outputs/extracts/<name>/financials.json` — structured financials
- `data/outputs/extracts/<name>/ratios.json` — computed ratios
- `data/outputs/reports/<name>_report.md` — full markdown report
- `data/outputs/excels/<name>_model.xlsx` — Excel workbook (if `--excel`)

> **⚠️ LLM Note:** The `analyze-pdf` pipeline calls Ollama for LLM-assisted table structuring.
> On CPU-only machines with `qwen2.5:3b`, each LLM call can take 2–10 minutes.
> For a 275-table report this can take a very long time. The heuristic extractor runs
> first and usually handles P&L correctly — LLM calls only trigger for ambiguous tables.
> If you interrupt and re-run, the PDF cache means extraction is free; only LLM calls repeat.

---

### 3. `annotate-pdf` — Overlay colour-coded financial highlights on the source PDF

```bash
# Run analyze-pdf first, then:
prime annotate-pdf path/to/annual_report.pdf
```

- Reads `financials.json` from the corresponding extract directory
- Writes `<extract_dir>/<name>_annotated.pdf`
- Green = P&L items, Blue = Balance Sheet, Orange = Cash Flow

---

### 4. `ask-report` — RAG Q&A: ask natural language questions about a report

```bash
prime ask-report \
  "What is the revenue and net profit for FY 2022?" \
  data/outputs/extracts/<report_name>/ \
  --embed-model nomic-embed-text \
  --model qwen2.5:3b
```

**Prerequisites:**
1. Run `parse-pdf` or `analyze-pdf` first to generate `text.md`
2. Have `nomic-embed-text` pulled in Ollama
3. First run builds a 400–500 chunk embedding index (takes ~30–60 seconds)
4. Subsequent runs use a cached index

> **⚠️ Do NOT** run `ask-report` without first pulling `nomic-embed-text`. It will silently
> fall back to random vectors and return nonsense answers.

---

### 5. `list-plugins` — Show loaded user plugins

```bash
prime list-plugins
```

- Scans `skills/user_custom/` for `.py` files with `on_extract`, `on_ratios`, or `on_report` hooks
- Plugins run automatically during `analyze-pdf`
- See `skills/user_custom/example_dupont_plugin.py` for the template

---

### 6. `analyze-batch` — Run the full pipeline on a folder of PDFs

```bash
prime analyze-batch path/to/pdf_folder/ --excel
```

- Processes every `.pdf` in the directory sequentially
- Generates individual outputs for each file

---

### 7. `analyze-trends` — Multi-year trend analysis across multiple reports

```bash
prime analyze-trends path/to/pdf_folder/
```

- Groups reports by company (detected from filename / content)
- Generates a consolidated multi-year trend summary

---

### 8. `export-sheets` — Export to Google Sheets

```bash
pip install -e ".[sheets]"

prime export-sheets \
  data/outputs/extracts/<name>/financials.json \
  data/outputs/extracts/<name>/ratios.json \
  --sheet-id "YOUR_GOOGLE_SHEET_ID"
```

- Requires a Google service account credentials file
- Set `PRIME_SHEETS_CREDENTIALS` env var to the path of your credentials JSON

---

### 9. `chat` — Interactive LLM chat about financials

```bash
prime chat --model qwen2.5:3b
```

- Streams responses from Ollama
- Loads skill documents (Ind AS rules, ratio definitions, etc.) into context
- Enforces SEBI guardrails on every response

---

## Running the Streamlit Dashboard

```bash
# Make sure the venv is active and dependencies installed
source .venv/bin/activate
pip install streamlit   # if not already installed via .[all]

streamlit run streamlit_app.py
```

The dashboard opens at `http://localhost:8501`. Upload a PDF, run analysis, and explore financials interactively.

---

## Running Tests

```bash
source .venv/bin/activate
pip install pytest
pytest tests/ -v
```

All 140 tests should pass. 1 test (`test_sandbox_runs_python`) is skipped unless Docker is running.

---

## Project Structure

```
src/prime/
├── agent/          # Controller, state machine, guardrails
├── cli/            # Typer CLI (banner, all commands)
├── core/           # Logging, Pydantic schemas
├── dashboard/      # Streamlit dashboard app
├── llm/            # Ollama client, prompt builder, skill router, LLM extraction
├── plugins/        # Plugin loader and base class
└── tools/          # PDF, financials, Excel, annotation, RAG, sheets, sandbox tools

skills/
├── analysis_templates/   # Ratio definitions, Excel schema, report format rules
├── global_context/       # IFRS rules, SEC 10-K rules, global unit normalization
├── indian_context/       # Ind AS rules, Indian unit normalization, SEBI compliance
└── user_custom/          # Drop-in plugin scripts (auto-discovered)

data/
├── samples/        # Place input PDF files here
└── outputs/
    ├── extracts/   # Per-PDF extraction results (text.md, tables/, JSON files)
    ├── reports/    # Generated markdown reports
    └── excels/     # Generated Excel workbooks
```

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `PRIME_MODEL` | `qwen2.5:3b` | Ollama model for LLM extraction and chat |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `PRIME_LOG_LEVEL` | `INFO` | Log verbosity: `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `PRIME_SKILLS_DIR` | `skills` | Path to skills directory |
| `PRIME_SHEETS_ID` | *(none)* | Default Google Sheet ID |
| `PRIME_SHEETS_CREDENTIALS` | *(none)* | Path to Google service account JSON |

---

## Common Pitfalls — What NOT to Do

| ❌ Don't | ✅ Do instead |
|---|---|
| Install into system Python | Always use `python -m venv .venv` and activate it |
| Run `analyze-pdf` without Ollama running | Start Ollama first: `ollama serve` |
| Run `ask-report` without `nomic-embed-text` pulled | `ollama pull nomic-embed-text` first |
| Kill `analyze-pdf` mid-run and expect it to resume | Re-running is safe — PDF cache is instant; only LLM calls repeat |
| Use `--format indian` on a US/IFRS report | Omit `--format` to let PRIME auto-detect |
| Run Streamlit without installing `streamlit` | `pip install -e ".[all]"` includes streamlit |
| Expect balance sheet data without Ollama | B/S and CF extraction relies on LLM; P&L is heuristic-only |
| Put PDFs anywhere other than `data/samples/` | Any path works, but `data/samples/` is the convention |
| Use `analyze-batch` on a folder with non-PDF files | It only processes `.pdf` files; other files are skipped |

---

## SEBI Compliance

PRIME is designed to be SEBI-safe:
- Never provides buy/sell/hold recommendations
- No target prices, stop losses, or portfolio advice
- All outputs carry mandatory educational disclaimers
- Guardrails are enforced at both prompt and response levels

---

## License

MIT License — see [LICENSE](LICENSE) for details.
