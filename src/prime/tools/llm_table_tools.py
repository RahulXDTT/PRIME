from __future__ import annotations

from typing import Dict, Any, List
import json

from prime.core.logging import get_logger
from prime.llm.ollama_client import ollama_chat, OllamaError
from prime.llm.prompt_builder import build_prompt_from_template

log = get_logger("llm_table_parser")

# A template for the prompt to send to the LLM for table parsing
TABLE_PARSING_TEMPLATE = """
You are an expert financial analyst specializing in parsing complex and messy tables from Indian annual reports.
Your task is to extract structured financial data from the given table text.

The table below is a CSV representation of a table extracted from a PDF.
It might be messy, with merged cells, multi-line rows, and inconsistent formatting.

**Table to Parse:**
```csv
{{table_csv}}
```

**Instructions:**
1.  Analyze the structure of the table.
2.  Identify the financial line items and their corresponding values for each period.
3.  Return a clean JSON object mapping each line item to its values for the identified periods.
4.  The JSON keys should be the normalized line item names (e.g., "RevenueFromOperations", "TotalAssets").
5.  The values should be a dictionary mapping the period (e.g., "FY2022", "FY2021") to the numeric value.
6.  If a value is not present for a period, omit it from the JSON.
7.  Ensure the output is a single, valid JSON object and nothing else.

**Example Output Format:**
```json
{
  "RevenueFromOperations": {
    "FY2022": 12345.67,
    "FY2021": 11223.34
  },
  "OtherIncome": {
    "FY2022": 543.21,
    "FY2021": 432.10
  }
}
```

**JSON Output:**
"""


def parse_table_with_llm(table_csv: str) -> Dict[str, Any]:
    """
    Uses an LLM to parse a CSV string representing a table into a structured JSON object.

    Args:
        table_csv: The CSV content of the table to parse.

    Returns:
        A dictionary with the structured data extracted from the table.
    """
    prompt = build_prompt_from_template(TABLE_PARSING_TEMPLATE, {"table_csv": table_csv})

    try:
        response = ollama_chat(
            messages=[{"role": "user", "content": prompt}],
            response_format="json",
        )
        if response:
            # The response should be a JSON string, so we parse it.
            return json.loads(response)
    except (OllamaError, json.JSONDecodeError) as e:
        log.error(f"Failed to parse table with LLM: {e}")
        return {}

    return {}
