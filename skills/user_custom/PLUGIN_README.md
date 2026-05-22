# PRIME Plugin System — User Guide

Place `.py` files in this directory to extend PRIME without modifying core code.

## Quick Start

Create any `.py` file (e.g., `my_company.py`) with one or more hook functions:

```python
# skills/user_custom/my_company.py

def on_extract(state: dict) -> dict:
    """Called after financials are extracted. Modify or fix extracted values."""
    # Example: add a computed EBITDA if not detected
    for period, data in state.get("data", {}).items():
        ebit = (data.get("ebit") or {}).get("value")
        dep  = (data.get("depreciation") or {}).get("value")
        if ebit is not None and dep is not None:
            if not data.get("ebitda"):
                data["ebitda"] = {"value": ebit + dep, "raw_text": "computed",
                                   "unit": state.get("unit", ""), "source_table": "plugin",
                                   "source_page": 0, "confidence": 0.7}
    return state


def on_ratios(financials: dict, ratios: dict) -> dict:
    """Called after standard ratios are computed. Add custom ratios."""
    for period in financials.get("periods", []):
        rev = (financials["data"].get(period, {}).get("revenue_from_operations") or {}).get("value")
        ta  = (financials["data"].get(period, {}).get("total_assets") or {}).get("value")
        if rev and ta:
            ratios.setdefault("ratios", {}).setdefault("asset_turnover", {})[period] = round(rev / ta, 4)
    return ratios


def on_report(report_lines: list, state: dict) -> list:
    """Called before the report is written. Append custom sections."""
    report_lines.append("\n---\n## Custom Analysis\n\n*This section was added by my_company.py plugin.*\n")
    return report_lines
```

## Available Hook Functions

| Function | Arguments | Must return |
|---|---|---|
| `on_extract(state)` | `state` = financials dict (same schema as `financials.json`) | modified `state` dict |
| `on_ratios(financials, ratios)` | `financials` = financials dict, `ratios` = ratios dict | modified `ratios` dict |
| `on_report(report_lines, state)` | `report_lines` = list of markdown lines, `state` = financials dict | modified `report_lines` list |

All hooks are optional — only define the ones you need.

## Class-Based Plugins

You can also subclass `PluginBase`:

```python
from prime.plugins import PluginBase

class MyPlugin(PluginBase):
    def on_extract(self, state: dict) -> dict:
        # fix something
        return state
```

## Error Safety

If your plugin raises an exception, PRIME logs a warning and continues
without applying your plugin's changes. The pipeline is never broken by a
buggy plugin.

## Configuration

- Default directory: `skills/user_custom/`
- Override: set the `PRIME_PLUGINS_DIR` environment variable.
- Files starting with `_` are skipped.

## financials.json Schema Reference

```json
{
  "company": "Acme Corp",
  "currency": "INR",
  "unit": "₹ Cr",
  "periods": ["FY 2023", "FY 2022"],
  "data": {
    "FY 2023": {
      "revenue_from_operations": {
        "value": 1234.56,
        "raw_text": "1,234.56",
        "unit": "₹ Cr",
        "source_table": "page_045_table_02.csv",
        "source_page": 45,
        "confidence": 0.92
      }
    }
  }
}
```
