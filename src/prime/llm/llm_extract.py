"""
LLM-assisted financial extraction.

Uses the configured Ollama model to interpret ambiguous table structures 
that heuristic/regex extraction cannot handle. This dramatically improves 
balance sheet and cash flow extraction recall.
"""
from __future__ import annotations

import ast
import json
import re
from typing import Any, Dict, List, Optional

from prime.core.logging import get_logger
from prime.llm.ollama_client import ollama_chat, OllamaError

log = get_logger("llm_extract")

_EXTRACTION_SYSTEM_PROMPT = """You are a financial data extraction assistant.
Given a table or text from an Indian company's annual report, extract the requested 
financial line items. Return ONLY a valid JSON object.

Rules:
- Return numbers without commas (e.g., 89787.4 not 89,787.4)
- Use null for missing values
- Do NOT invent numbers — only extract what is explicitly stated
- Prefer the most recent period's data
- Strict JSON only: double-quoted keys/strings, no trailing commas, no comments
- Do not wrap output in code fences or add any extra text
- Educational context only — no investment advice
"""

_EXTRACTION_USER_TEMPLATE = """Extract these financial items from the following table/text.

Context hints (may be empty):
- Statement type: {statement_hint}
- Unit hint: {unit_hint}
- Detected periods: {periods_hint}

Fields to extract (return all that are present):
- total_assets
- total_equity 
- total_borrowings
- current_assets
- current_liabilities
- revenue_from_operations
- profit_before_tax
- profit_after_tax
- finance_costs
- depreciation
- ebitda

Return JSON like:
{{
  "periods": {{"<period_label>": {{"total_assets": <number_or_null>, "total_equity": <number_or_null>, ...}}}}
}}

TEXT:
{text}
"""


def llm_extract_financials(
    text: str,
    model: Optional[str] = None,
    timeout: int = 180,
    periods: Optional[List[str]] = None,
    unit_hint: Optional[str] = None,
    statement_hint: Optional[str] = None,
) -> Dict[str, Dict[str, Optional[float]]]:
    """
    Use the LLM to extract financial line items from ambiguous text.

    Args:
        text: The raw text (from a table CSV or text.md page)
        model: Ollama model name (defaults to PRIME_MODEL env)
        timeout: Request timeout

    Returns:
        Dict of {period: {field_name: value_or_none}}
    """
    if not text or len(text.strip()) < 50:
        return {}

    # Truncate very long text to keep within context limits
    truncated = text[:8000]

    periods_hint = ", ".join(periods or []) or ""
    unit_hint = unit_hint or ""
    statement_hint = statement_hint or ""

    messages = [
        {"role": "system", "content": _EXTRACTION_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": _EXTRACTION_USER_TEMPLATE.format(
                text=truncated,
                periods_hint=periods_hint,
                unit_hint=unit_hint,
                statement_hint=statement_hint,
            ),
        },
    ]

    try:
        response = ollama_chat(messages, model=model, timeout=timeout, response_format="json")
    except OllamaError as e:
        log.warning("LLM extraction failed (Ollama error): %s", e)
        return {}

    # Parse JSON from response
    return _parse_llm_response(response)


def _parse_llm_response(response: str) -> Dict[str, Dict[str, Optional[float]]]:
    """Parse the LLM's JSON response, handling common formatting issues."""
    response = response.strip()

    # Prefer fenced code block content if present
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", response, re.I)
    if fence_match:
        response = fence_match.group(1).strip()

    # Try to find JSON block in the response
    json_match = re.search(r"\{[\s\S]*\}", response)
    if not json_match:
        log.warning("No JSON found in LLM response")
        return {}

    json_str = json_match.group(0)

    def _try_json_load(s: str) -> Optional[Dict[str, Any]]:
        try:
            return json.loads(s)
        except json.JSONDecodeError as e:
            log.debug("JSON parsing failed: %s", e)
            return None

    def _try_literal_eval(s: str) -> Optional[Dict[str, Any]]:
        try:
            parsed = ast.literal_eval(s)
        except (ValueError, SyntaxError) as e:
            log.debug("ast.literal_eval failed: %s", e)
            return None
        return parsed if isinstance(parsed, dict) else None

    def _repair_jsonish(s: str) -> str:
        # Remove trailing commas before } or ]
        s = re.sub(r",\s*([}\]])", r"\1", s)
        # Quote unquoted keys: {foo: 1} -> {"foo": 1}
        s = re.sub(r"([\{,]\s*)([A-Za-z_][A-Za-z0-9_]*)(\s*:)" , r"\1\"\2\"\3", s)
        return s

    json_clean = _repair_jsonish(json_str)

    parsed = _try_json_load(json_clean)
    if parsed is None:
        # Replace JSON null/true/false for Python literal eval
        jsonish = re.sub(r"\bnull\b", "None", json_clean, flags=re.I)
        jsonish = re.sub(r"\btrue\b", "True", jsonish, flags=re.I)
        jsonish = re.sub(r"\bfalse\b", "False", jsonish, flags=re.I)
        parsed = _try_literal_eval(jsonish)

    if parsed is None:
        # Last resort: swap single quotes to double quotes and retry JSON
        json_quote_fixed = json_clean.replace("'", "\"")
        parsed = _try_json_load(json_quote_fixed)

    if parsed is None:
        log.warning("Failed to parse LLM JSON after cleanup")
        return {}

    # Normalize the response structure
    result: Dict[str, Dict[str, Optional[float]]] = {}

    periods_data = parsed.get("periods", parsed)

    if isinstance(periods_data, dict):
        for period, fields in periods_data.items():
            if isinstance(fields, dict):
                cleaned: Dict[str, Optional[float]] = {}
                for key, val in fields.items():
                    if isinstance(val, (int, float)):
                        cleaned[key] = float(val)
                    elif val is None:
                        cleaned[key] = None
                    # Skip non-numeric values
                if cleaned:
                    result[period] = cleaned

    return result
