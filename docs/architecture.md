# PRIME Architecture

## Overview

PRIME (Processing Reports for Intelligence, Metrics & Extraction) is a modular pipeline for extracting, structuring, and analyzing Indian company annual reports.

## Pipeline Flow

```
PDF Input
    │
    ▼
┌──────────────┐
│  PDF Parser  │  PyMuPDF (text) + pdfplumber (tables)
│  pdf_tools   │
└──────┬───────┘
       │
       ▼
┌──────────────────┐
│  Financials      │  Heuristic regex → text-blob fallback → LLM fallback
│  financials_tools│
└──────┬───────────┘
       │
       ▼
┌──────────────┐
│  Ratios      │  Computed from structured financials
│  (embedded)  │
└──────┬───────┘
       │
       ├──────────────┐
       ▼              ▼
┌─────────────┐  ┌──────────────┐
│   Report    │  │    Excel     │
│   (Markdown)│  │   (.xlsx)    │
└─────────────┘  └──────────────┘
```

## Module Reference

### `agent/controller.py`
Orchestrates the multi-step pipeline: parse → structure → sandbox → report → excel.

### `agent/state.py`
Dataclasses for pipeline state, inputs, config, and plan steps.

### `agent/guardrails.py`
SEBI compliance guardrails — blocks investment advice prompts.

### `tools/pdf_tools.py`
PDF extraction using PyMuPDF for text and pdfplumber for tabular data.

### `tools/financials_tools.py`
Three-tier extraction: structured CSV → text-blob fallback → LLM fallback.

### `tools/excel_tools.py`
Generates `.xlsx` financial model workbooks via openpyxl.

### `tools/sandbox_tools.py`
Docker-sandboxed Python execution for user-specified analysis scripts.

### `llm/ollama_client.py`
Streaming and non-streaming Ollama HTTP client.

### `llm/prompt_builder.py`
Loads markdown skill files and builds system prompts with context injection.

### `llm/skill_router.py`
Keyword-based routing to select relevant skill files per user query.

### `llm/llm_extract.py`
LLM-assisted extraction for ambiguous table structures.

### `core/logging.py`
Centralized logging configuration (`prime.*` namespace).

### `core/schemas.py`
Pydantic schemas for validating all JSON I/O.

## Skills System

Skills are markdown files in `skills/` that get injected into LLM system prompts:

- `indian_context/` — Always loaded (SEBI, Ind AS, units)
- `analysis_templates/` — Loaded when queries match keywords (ratios, reports, Excel)
- `user_custom/` — Auto-discovered user-defined skill files
