# src/prime/plugins/__init__.py
"""
PRIME Plugin System
===================

Drop-in Python files placed in ``skills/user_custom/`` (or any directory
registered via the ``PRIME_PLUGINS_DIR`` environment variable) are auto-loaded
at analysis time, letting you customise extraction, ratios, and report output
without modifying the core codebase.

Plugin Interface
----------------
A plugin is any Python module that defines one or more of the following
top-level functions:

on_extract(state: dict) -> dict
    Called after financials are extracted.  Receives and must return the
    full ``financials_data`` dictionary.  Use this to add/override line items,
    fix company-specific quirks, or reject spurious values.

    Example::

        def on_extract(state: dict) -> dict:
            # Force EBITDA = EBIT + Depreciation for this company
            for period, data in state.get("data", {}).items():
                ebit = (data.get("ebit") or {}).get("value")
                dep  = (data.get("depreciation") or {}).get("value")
                if ebit is not None and dep is not None:
                    data.setdefault("ebitda", {})["value"] = ebit + dep
            return state

on_ratios(financials: dict, ratios: dict) -> dict
    Called after standard ratios are computed.  Receives the financials dict
    and must return the (possibly augmented) ratios dict.

    Example::

        def on_ratios(financials: dict, ratios: dict) -> dict:
            # Add a custom "Asset Turnover" ratio
            for period in financials.get("periods", []):
                rev = (financials["data"].get(period, {}).get("revenue_from_operations") or {}).get("value")
                ta  = (financials["data"].get(period, {}).get("total_assets") or {}).get("value")
                if rev and ta:
                    ratios.setdefault("ratios", {}).setdefault("asset_turnover", {})[period] = round(rev / ta, 4)
            return ratios

on_report(report_lines: list[str], state: dict) -> list[str]
    Called just before the report markdown is written.  Receives the list of
    report lines and must return the (possibly modified) list.

    Example::

        def on_report(report_lines: list, state: dict) -> list:
            report_lines.append("\\n---\\n*Custom section added by MyPlugin.*")
            return report_lines

Plugin Discovery
----------------
- Plugins are loaded from ``skills/user_custom/*.py`` by default.
- Set ``PRIME_PLUGINS_DIR`` to override or add additional directories.
- File names starting with ``_`` are skipped.
- All three hook functions are optional; only defined ones are called.

Error Isolation
---------------
If a plugin raises an exception it is logged as a warning and execution
continues without the plugin's output — the pipeline is never broken by a
buggy plugin.
"""
from __future__ import annotations

from abc import ABC
from typing import Any, Callable, Dict, List, Optional


class PluginBase(ABC):
    """Optional base class for plugins that prefer class-based definitions."""

    def on_extract(self, state: Dict[str, Any]) -> Dict[str, Any]:
        return state

    def on_ratios(self, financials: Dict[str, Any], ratios: Dict[str, Any]) -> Dict[str, Any]:
        return ratios

    def on_report(self, report_lines: List[str], state: Dict[str, Any]) -> List[str]:
        return report_lines


# Convenience type aliases
ExtractHook = Callable[[Dict[str, Any]], Dict[str, Any]]
RatiosHook  = Callable[[Dict[str, Any], Dict[str, Any]], Dict[str, Any]]
ReportHook  = Callable[[List[str], Dict[str, Any]], List[str]]
