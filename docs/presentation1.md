---
marp: true
theme: uncover
paginate: true
style: |
  /* ═══ BASE ═══ */
  section {
    font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
    background: #000000;
    color: #e5e5e7;
    padding: 60px 70px;
    justify-content: flex-start;
  }

  /* ─── Pixel-dot background pattern (static, export-safe) ─── */
  section::before {
    content: '';
    position: absolute;
    inset: 0;
    z-index: 0;
    opacity: 0.10;
    background-image:
      radial-gradient(1.5px 1.5px at 10px 10px,  #a45afb 60%, transparent 100%),
      radial-gradient(1.5px 1.5px at 30px 40px,  #e74dd3 60%, transparent 100%),
      radial-gradient(1px   1px   at 55px 15px,  #a45afb 50%, transparent 100%),
      radial-gradient(1.5px 1.5px at 70px 55px,  #e74dd3 50%, transparent 100%),
      radial-gradient(1px   1px   at 90px 30px,  #a45afb 60%, transparent 100%);
    background-size: 100px 70px;
  }

  /* ─── Ambient glow (no blur filter) ─── */
  section::after {
    content: '';
    position: absolute;
    z-index: 0;
    width: 500px; height: 500px;
    border-radius: 50%;
    top: -15%; right: -10%;
    background: radial-gradient(circle, rgba(164,90,251,0.12) 0%, rgba(164,90,251,0.04) 40%, transparent 70%);
    pointer-events: none;
  }

  section > * { position: relative; z-index: 1; }

  /* ═══ TYPOGRAPHY ═══ */
  h1 {
    font-weight: 800;
    letter-spacing: -0.03em;
    background: linear-gradient(135deg, #a45afb 0%, #e74dd3 55%, #e5e5e7 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    margin-bottom: 8px;
  }
  h2 {
    font-weight: 700;
    letter-spacing: -0.02em;
    color: #e5e5e7;
    border: none;
    margin-bottom: 4px;
  }
  h3 {
    font-weight: 500;
    color: #a45afb;
    font-size: 0.95em;
    letter-spacing: 0.01em;
  }
  strong { color: #e74dd3; }
  em     { color: #a45afb; font-style: normal; }

  /* ═══ CODE ═══ */
  code {
    font-family: 'Courier New', Consolas, monospace;
    background: rgba(164,90,251,0.10);
    color: #e74dd3;
    padding: 2px 8px;
    border-radius: 6px;
    border: 1px solid rgba(164,90,251,0.15);
    font-size: 0.88em;
  }
  pre {
    background: rgba(8,8,18,0.95) !important;
    border: 1px solid rgba(164,90,251,0.2);
    border-radius: 14px !important;
    padding: 24px !important;
  }
  pre code {
    background: transparent !important;
    border: none !important;
    color: #e5e5e7 !important;
    font-size: 0.8em;
  }

  /* ═══ TABLE ═══ */
  table {
    font-size: 0.78em;
    width: 100%;
    border-collapse: separate;
    border-spacing: 0;
    border-radius: 12px;
    overflow: hidden;
    border: 1px solid rgba(164,90,251,0.15);
  }
  th {
    background: linear-gradient(135deg, rgba(164,90,251,0.18), rgba(231,77,211,0.10));
    color: #e5e5e7;
    font-weight: 600;
    padding: 10px 14px;
    text-align: left;
    border-bottom: 1px solid rgba(164,90,251,0.2);
  }
  td {
    background: rgba(0,0,0,0.4);
    padding: 8px 14px;
    border-bottom: 1px solid rgba(164,90,251,0.06);
  }
  tr:last-child td { border-bottom: none; }
  tr:hover td { background: rgba(164,90,251,0.06); }

  /* ═══ BLOCKQUOTE — accent bar ═══ */
  blockquote {
    border-left: 3px solid #e74dd3;
    background: linear-gradient(90deg, rgba(231,77,211,0.06), transparent);
    padding: 12px 20px;
    border-radius: 0 10px 10px 0;
    font-size: 0.9em;
    color: #e5e5e7;
  }

  /* ═══ LISTS ═══ */
  ul { list-style: none; padding-left: 0; }
  ul li {
    position: relative;
    padding-left: 22px;
    margin-bottom: 6px;
    line-height: 1.65;
  }
  ul li::before {
    content: '▸';
    position: absolute;
    left: 0;
    color: #a45afb;
    font-weight: 700;
  }

  /* ═══ PAGE NUMBER ═══ */
  section.has-paginate::after {
    font-size: 11px;
    color: rgba(164,90,251,0.4);
  }

  /* ═══ LEAD SLIDE ═══ */
  section.lead {
    justify-content: center;
    text-align: center;
    padding: 80px;
  }
  section.lead h1 {
    font-size: 3em;
    margin-bottom: 16px;
  }
  section.lead h3 {
    color: rgba(229,229,231,0.5);
    font-weight: 400;
    font-size: 1em;
    letter-spacing: 0.02em;
  }
  section.lead::after {
    top: auto; bottom: -15%; left: -10%; right: auto;
    background: radial-gradient(circle, rgba(231,77,211,0.15) 0%, transparent 70%);
  }

  /* ═══ DIVIDER LINE ═══ */
  hr {
    border: none;
    height: 1px;
    background: linear-gradient(90deg, transparent, #a45afb, #e74dd3, transparent);
    opacity: 0.35;
    margin: 20px 0;
  }

  /* ═══ BADGE ═══ */
  .badge {
    display: inline-block;
    font-size: 0.7em;
    font-weight: 600;
    letter-spacing: 0.06em;
    padding: 4px 14px;
    border-radius: 999px;
    border: 1px solid rgba(164,90,251,0.25);
    background: rgba(164,90,251,0.08);
    color: #a45afb;
  }


---

<!-- _class: lead -->
<!-- _paginate: false -->

# PRIME

### Processing Reports for Intelligence, Metrics & Extraction

<br/>

**An offline-first, SEBI-safe financial analysis agent
for Indian company annual reports**

<br/>

<span class="badge">Offline &nbsp;·&nbsp; SEBI-Safe &nbsp;·&nbsp; Deterministic</span>

---

## The Problem

### Why This Matters

- **Indian annual reports** are dense — 200+ page PDFs with complex Ind AS financials
- **Manual extraction** of P&L, Balance Sheet, and Cash Flow is error-prone & slow
- **Existing tools** are cloud-only, expensive, or ignore Indian accounting standards
- **Regulatory risk** — SEBI prohibits unregistered investment advice; most AI tools have zero guardrails
- **No structured output** — analysts re-type data into Excel, losing provenance and auditability

---

## What PRIME Does

### End-to-End Financial Intelligence Pipeline

| Capability | Description |
|---|---|
| **PDF Extraction** | Text + tables from annual reports — PyMuPDF & pdfplumber |
| **Structured Financials** | P&L · Balance Sheet · Cash Flow — extracted with provenance |
| **Ratio Computation** | ROE · ROA · ROCE · D/E · margins — auto-calculated |
| **Markdown Reports** | Reports with sources, disclaimers & data quality notes |
| **Excel Workbooks** | Auto-generated `.xlsx` — Inputs, Ratios, Summary sheets |
| **Interactive Chat** | Query the report via a local LLM (Ollama) |
| **SEBI Guardrails** | Hard-blocks investment advice — educational only |

---

## Architecture

### Modular Pipeline Design

```
  PDF Input
      │
      ▼
  ┌──────────────────┐
  │   PDF Parser      │   PyMuPDF (text) + pdfplumber (tables)
  └────────┬─────────┘
           ▼
  ┌──────────────────┐
  │   Financials      │   Regex → text-blob → LLM fallback
  └────────┬─────────┘
           ▼
  ┌──────────────────┐
  │   Ratio Engine    │   Computed from structured financials
  └────────┬─────────┘
      ┌────┴────┐
      ▼         ▼
  ┌────────┐ ┌────────┐
  │ Report │ │ Excel  │   + Optional: Docker Sandbox
  └────────┘ └────────┘
```

---

## Three-Tier Extraction

### Maximizing Accuracy for Indian Financial Statements

**Tier 1 — Structured CSV Parsing**
- Direct table extraction via pdfplumber
- Keyword scoring identifies P&L, Balance Sheet, Cash Flow
- Cell density analysis filters noise tables

**Tier 2 — Text-Blob Fallback**
- Regex-based extraction from raw Markdown text
- Pattern matching for Indian terms — *PAT*, *EBITDA*, *Revenue from Operations*

**Tier 3 — LLM-Assisted Extraction**
- Local Ollama LLM for ambiguous structures
- Prompt-engineered with Ind AS context & skill documents
- Zero cloud dependency — 100% local hardware

> Every value carries **provenance** — source table, page, confidence score, unit.

---

## Skills System & LLM

### Context-Aware Intelligence

| Category | Contents | Loaded |
|---|---|---|
| **Indian Context** | SEBI compliance · Ind AS · unit normalization | Always |
| **Analysis Templates** | Ratio definitions · report format · Excel schema | Keyword-matched |
| **User Custom** | Drop-in `.md` files in `skills/user_custom/` | Auto-discovered |

---

**Skill Router** — selects only relevant skills per query, keeping prompts lean.

**LLM Stack**
- *Ollama* — local inference, no API keys, no cloud
- *qwen2.5:3b* — runs on 8 GB RAM
- Streaming & non-streaming chat
- Prompt builder assembles system prompt from skills + context

---

## SEBI Compliance & Guardrails

### Regulatory Safety Built Into the Core

**Blocked — Always Refused**
- ❌ Buy / Sell / Hold recommendations
- ❌ Target prices · stop losses · entry/exit prices
- ❌ Portfolio allocation or rebalancing advice
- ❌ Options / derivatives trading tips

**Allowed — Educational Only**
- ✅ Ratio interpretation & trend analysis
- ✅ Financial statement reading guidance
- ✅ Risk identification & data quality notes
- ✅ Neutral Excel templates and models

---

**How it works:** 10+ regex patterns scan every prompt → `GuardrailDecision` allows or denies with reasons → refusal offers educational alternatives → mandatory disclaimer on *all* outputs.

---

## Output Artifacts

### What PRIME Generates

**Extraction Directory** — per-PDF structured output
```
extracts/Annual_Report_2022/
├── text.md              # Full text
├── meta.json            # PDF metadata
├── financials.json      # Line items + provenance
├── ratios.json          # Computed ratios
├── tables_index.json    # Table classification
└── tables/              # Individual CSVs
```

**Markdown Report** — Executive summary · P&L · Balance Sheet · ratios · risk notes · SEBI disclaimer

**Excel Workbook** — `.xlsx` with **Inputs** · **Ratios** · **Summary** sheets, pre-formatted

---

## Tech Stack

### Built for Reliability, Privacy & Extensibility

| Layer | Technology | Why |
|---|---|---|
| **CLI** | Typer + Rich | Beautiful terminal UX |
| **PDF** | PyMuPDF + pdfplumber | Best text + table extraction combo |
| **Schemas** | Pydantic | Strict JSON I/O validation |
| **LLM** | Ollama (local) | Zero cloud, full data privacy |
| **Excel** | openpyxl | Native .xlsx with formatting |
| **Sandbox** | Docker | Isolated Python execution |
| **Data** | Pandas + NumPy | Numerical computation |
| **Tests** | pytest | 10 modules, full coverage |

---

**Design Principles:** *Offline-first* · *Deterministic* · *Provenance tracking* · *Modular & testable*

---

## Getting Started & Roadmap

### Quick Setup

```bash
git clone https://github.com/RahulXDTT/PRIME.git && cd PRIME
pip install -e .
prime analyze-pdf report.pdf --company "TCS" --excel
```

### Roadmap

| Status | Feature |
|---|---|
| ✅ Done | PDF extraction · financials · ratios · reports · Excel · guardrails |
| ✅ Done | Skill router · Ollama integration · sandbox execution |
| 🔜 Next | Multi-year trend analysis & YoY comparison |
| 🔜 Next | Batch processing for multiple PDFs |
| 🔜 Next | Web UI dashboard — Next.js (scaffolded) |
| 🔜 Next | Peer comparison across companies |

---

<!-- _class: lead -->
<!-- _paginate: false -->

# Thank You

### PRIME — Offline · SEBI-Safe · Intelligent

<br/>

**GitHub** — [github.com/RahulXDTT/PRIME](https://github.com/RahulXDTT/PRIME)

> *"Process reports, not opinions."*

<br/>

🐍 Python &nbsp;·&nbsp; 🦙 Ollama &nbsp;·&nbsp; 📊 openpyxl &nbsp;·&nbsp; 🔒 SEBI Guardrails
