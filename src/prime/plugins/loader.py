# src/prime/plugins/loader.py
"""
Plugin loader for PRIME.

Scans the configured plugins directory for ``*.py`` files, imports them as
modules, and exposes a registry object that the AgentController can call.
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from prime.core.logging import get_logger
from prime.plugins import ExtractHook, RatiosHook, ReportHook

log = get_logger("plugins")

_DEFAULT_PLUGINS_DIR = Path(__file__).parent.parent.parent.parent.parent / "skills" / "user_custom"
# Resolved at call time so tests can override via env var without import-time coupling.


def _resolve_plugins_dir() -> Path:
    env_dir = os.getenv("PRIME_PLUGINS_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    # Walk up from this file to find the project root's skills/user_custom
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "skills" / "user_custom"
        if candidate.exists():
            return candidate
    return _DEFAULT_PLUGINS_DIR


class PluginRegistry:
    """Holds references to all successfully loaded plugin hooks."""

    def __init__(self) -> None:
        self._extract_hooks:  List[ExtractHook]  = []
        self._ratios_hooks:   List[RatiosHook]   = []
        self._report_hooks:   List[ReportHook]   = []
        self._loaded_files:   List[str]          = []

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------

    def _register_module(self, module: Any, source_file: str) -> None:
        found = False
        if callable(getattr(module, "on_extract", None)):
            self._extract_hooks.append(module.on_extract)
            found = True
        if callable(getattr(module, "on_ratios", None)):
            self._ratios_hooks.append(module.on_ratios)
            found = True
        if callable(getattr(module, "on_report", None)):
            self._report_hooks.append(module.on_report)
            found = True

        # Also support class-based plugins that subclass PluginBase
        from prime.plugins import PluginBase
        for name in dir(module):
            obj = getattr(module, name)
            try:
                if isinstance(obj, type) and issubclass(obj, PluginBase) and obj is not PluginBase:
                    instance = obj()
                    self._extract_hooks.append(instance.on_extract)
                    self._ratios_hooks.append(instance.on_ratios)
                    self._report_hooks.append(instance.on_report)
                    found = True
            except Exception:
                pass

        if found:
            self._loaded_files.append(source_file)
            log.info("Plugin loaded: %s", source_file)
        else:
            log.debug("Plugin file has no recognized hooks, skipped: %s", source_file)

    # ------------------------------------------------------------------
    # Dispatch
    # ------------------------------------------------------------------

    def run_extract_hooks(self, state: Dict[str, Any]) -> Dict[str, Any]:
        for hook in self._extract_hooks:
            try:
                state = hook(state) or state
            except Exception as e:
                log.warning("Plugin on_extract hook raised an error (skipping): %s", e)
        return state

    def run_ratios_hooks(self, financials: Dict[str, Any], ratios: Dict[str, Any]) -> Dict[str, Any]:
        for hook in self._ratios_hooks:
            try:
                ratios = hook(financials, ratios) or ratios
            except Exception as e:
                log.warning("Plugin on_ratios hook raised an error (skipping): %s", e)
        return ratios

    def run_report_hooks(self, report_lines: List[str], state: Dict[str, Any]) -> List[str]:
        for hook in self._report_hooks:
            try:
                report_lines = hook(report_lines, state) or report_lines
            except Exception as e:
                log.warning("Plugin on_report hook raised an error (skipping): %s", e)
        return report_lines

    @property
    def loaded_count(self) -> int:
        return len(self._loaded_files)

    @property
    def loaded_files(self) -> List[str]:
        return list(self._loaded_files)


# ---------------------------------------------------------------------------
# Loader
# ---------------------------------------------------------------------------

def load_plugins(plugins_dir: Optional[Path] = None) -> PluginRegistry:
    """
    Discover and load all plugin files from `plugins_dir`.

    Args:
        plugins_dir: Directory to scan.  Defaults to ``skills/user_custom/``.

    Returns:
        A populated PluginRegistry.
    """
    registry = PluginRegistry()
    directory = plugins_dir or _resolve_plugins_dir()

    if not directory.exists():
        log.debug("Plugins directory does not exist: %s", directory)
        return registry

    plugin_files = sorted(directory.glob("*.py"))
    if not plugin_files:
        log.debug("No plugin files found in %s", directory)
        return registry

    for py_file in plugin_files:
        if py_file.name.startswith("_"):
            continue  # Skip __init__.py, _private.py etc.

        module_name = f"_prime_plugin_{py_file.stem}"
        try:
            spec = importlib.util.spec_from_file_location(module_name, py_file)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)  # type: ignore[union-attr]
            registry._register_module(module, str(py_file))
        except Exception as e:
            log.warning("Failed to load plugin %s: %s", py_file.name, e)

    if registry.loaded_count:
        log.info("Loaded %d plugin(s) from %s", registry.loaded_count, directory)
    return registry


# Module-level singleton — loaded lazily on first access
_registry: Optional[PluginRegistry] = None


def get_registry(force_reload: bool = False) -> PluginRegistry:
    """Return the global plugin registry, loading plugins on first call."""
    global _registry
    if _registry is None or force_reload:
        _registry = load_plugins()
    return _registry
