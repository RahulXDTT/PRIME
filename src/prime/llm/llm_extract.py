"""
LLM-assisted financial extraction.

Uses the configured Ollama model to interpret ambiguous table structures 
that heuristic/regex extraction cannot handle. This dramatically improves 
balance sheet and cash flow extraction recall.
"""
from __future__ import annotations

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
- Educational context only — no investment advice
"""

_EXTRACTION_USER_TEMPLATE = """Extract these financial items from the following table/text:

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
    timeout: int = 60,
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

    messages = [
        {"role": "system", "content": _EXTRACTION_SYSTEM_PROMPT},
        {"role": "user", "content": _EXTRACTION_USER_TEMPLATE.format(text=truncated)},
    ]

    try:
        response = ollama_chat(messages, model=model, timeout=timeout)
    except OllamaError as e:
        log.warning("LLM extraction failed (Ollama error): %s", e)
        return {}

    # Parse JSON from response
    return _parse_llm_response(response)


def _parse_llm_response(response: str) -> Dict[str, Dict[str, Optional[float]]]:
    """Parse the LLM's JSON response, handling common formatting issues."""
    response = response.strip()

    # Try to find JSON block in the response
    json_match = re.search(r"\{[\s\S]*\}", response)
    if not json_match:
        log.warning("No JSON found in LLM response")
        return {}

    json_str = json_match.group(0)

    try:
        parsed = json.loads(json_str)
    except json.JSONDecodeError as e:
        log.warning("Failed to parse LLM JSON: %s", e)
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
