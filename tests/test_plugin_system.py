# tests/test_plugin_system.py
"""Unit tests for the plugin system (plugins/__init__.py + plugins/loader.py)."""
from __future__ import annotations

import sys
from pathlib import Path
from textwrap import dedent

import pytest

from prime.plugins import PluginBase
from prime.plugins.loader import PluginRegistry, load_plugins


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _write_plugin(directory: Path, filename: str, code: str) -> Path:
    p = directory / filename
    p.write_text(dedent(code), encoding="utf-8")
    return p


# ---------------------------------------------------------------------------
# PluginRegistry — direct unit tests
# ---------------------------------------------------------------------------

class TestPluginRegistry:
    def test_starts_empty(self):
        reg = PluginRegistry()
        assert reg.loaded_count == 0
        assert reg.loaded_files == []

    def test_run_extract_hooks_passthrough_on_empty(self):
        reg = PluginRegistry()
        data = {"key": "value"}
        result = reg.run_extract_hooks(data)
        assert result == data

    def test_run_ratios_hooks_passthrough_on_empty(self):
        reg = PluginRegistry()
        ratios = {"pe_ratio": 15.0}
        result = reg.run_ratios_hooks({}, ratios)
        assert result == ratios

    def test_run_report_hooks_passthrough_on_empty(self):
        reg = PluginRegistry()
        lines = ["line 1", "line 2"]
        result = reg.run_report_hooks(lines, {})
        assert result == lines

    def test_extract_hook_transforms_state(self):
        reg = PluginRegistry()
        reg._extract_hooks.append(lambda s: {**s, "injected": True})
        result = reg.run_extract_hooks({"key": "val"})
        assert result["injected"] is True

    def test_ratios_hook_augments(self):
        reg = PluginRegistry()
        reg._ratios_hooks.append(lambda fin, r: {**r, "custom_ratio": 42.0})
        result = reg.run_ratios_hooks({}, {})
        assert result["custom_ratio"] == 42.0

    def test_report_hook_appends_line(self):
        reg = PluginRegistry()
        reg._report_hooks.append(lambda lines, s: lines + ["extra line"])
        result = reg.run_report_hooks(["orig"], {})
        assert "extra line" in result

    def test_error_in_extract_hook_is_isolated(self):
        reg = PluginRegistry()
        def bad_hook(state):
            raise RuntimeError("intentional error")
        reg._extract_hooks.append(bad_hook)
        # Should not raise; original state returned
        original = {"safe": True}
        result = reg.run_extract_hooks(original)
        assert result["safe"] is True

    def test_error_in_ratios_hook_is_isolated(self):
        reg = PluginRegistry()
        def bad_hook(fin, ratios):
            raise ValueError("boom")
        reg._ratios_hooks.append(bad_hook)
        result = reg.run_ratios_hooks({}, {"existing": 1})
        assert result["existing"] == 1

    def test_error_in_report_hook_is_isolated(self):
        reg = PluginRegistry()
        def bad_hook(lines, state):
            raise Exception("bad plugin")
        reg._report_hooks.append(bad_hook)
        result = reg.run_report_hooks(["hello"], {})
        assert result == ["hello"]

    def test_multiple_hooks_chained(self):
        reg = PluginRegistry()
        reg._extract_hooks.append(lambda s: {**s, "a": 1})
        reg._extract_hooks.append(lambda s: {**s, "b": 2})
        result = reg.run_extract_hooks({})
        assert result == {"a": 1, "b": 2}


# ---------------------------------------------------------------------------
# Function-based plugin loading
# ---------------------------------------------------------------------------

class TestFunctionBasedPlugins:
    def test_loads_on_extract(self, tmp_path):
        _write_plugin(tmp_path, "myplugin.py", """
            def on_extract(state):
                state["was_here"] = True
                return state
        """)
        reg = load_plugins(tmp_path)
        assert reg.loaded_count == 1
        result = reg.run_extract_hooks({})
        assert result.get("was_here") is True

    def test_loads_on_ratios(self, tmp_path):
        _write_plugin(tmp_path, "ratioplugin.py", """
            def on_ratios(financials, ratios):
                ratios["custom"] = 99
                return ratios
        """)
        reg = load_plugins(tmp_path)
        result = reg.run_ratios_hooks({}, {})
        assert result["custom"] == 99

    def test_loads_on_report(self, tmp_path):
        _write_plugin(tmp_path, "reportplugin.py", """
            def on_report(lines, state):
                return lines + ["added by plugin"]
        """)
        reg = load_plugins(tmp_path)
        result = reg.run_report_hooks([], {})
        assert "added by plugin" in result

    def test_skips_underscore_files(self, tmp_path):
        _write_plugin(tmp_path, "_private.py", """
            def on_extract(state):
                state["private"] = True
                return state
        """)
        reg = load_plugins(tmp_path)
        assert reg.loaded_count == 0

    def test_corrupt_file_does_not_abort_loading(self, tmp_path):
        _write_plugin(tmp_path, "bad.py", "this is not valid python!!!@@@")
        _write_plugin(tmp_path, "good.py", """
            def on_extract(state):
                state["good"] = True
                return state
        """)
        reg = load_plugins(tmp_path)
        # Only "good.py" should be registered
        assert reg.loaded_count == 1
        result = reg.run_extract_hooks({})
        assert result.get("good") is True

    def test_empty_directory_returns_empty_registry(self, tmp_path):
        reg = load_plugins(tmp_path)
        assert reg.loaded_count == 0

    def test_nonexistent_directory_returns_empty_registry(self, tmp_path):
        reg = load_plugins(tmp_path / "does_not_exist")
        assert reg.loaded_count == 0

    def test_file_with_no_hooks_is_skipped(self, tmp_path):
        _write_plugin(tmp_path, "nohooks.py", "X = 42\n")
        reg = load_plugins(tmp_path)
        assert reg.loaded_count == 0

    def test_multiple_plugins_both_run(self, tmp_path):
        _write_plugin(tmp_path, "plugin_a.py", """
            def on_extract(state):
                state["a"] = 1
                return state
        """)
        _write_plugin(tmp_path, "plugin_b.py", """
            def on_extract(state):
                state["b"] = 2
                return state
        """)
        reg = load_plugins(tmp_path)
        assert reg.loaded_count == 2
        result = reg.run_extract_hooks({})
        assert result["a"] == 1
        assert result["b"] == 2


# ---------------------------------------------------------------------------
# Class-based plugin loading
# ---------------------------------------------------------------------------

class TestClassBasedPlugins:
    def test_loads_class_based_plugin(self, tmp_path):
        _write_plugin(tmp_path, "classplugin.py", """
            from prime.plugins import PluginBase

            class MyPlugin(PluginBase):
                def on_extract(self, state):
                    state["class_plugin"] = True
                    return state
        """)
        reg = load_plugins(tmp_path)
        assert reg.loaded_count == 1
        result = reg.run_extract_hooks({})
        assert result.get("class_plugin") is True

    def test_class_on_ratios_hook(self, tmp_path):
        _write_plugin(tmp_path, "classplugin2.py", """
            from prime.plugins import PluginBase

            class RatioPlugin(PluginBase):
                def on_ratios(self, financials, ratios):
                    ratios["class_ratio"] = 123
                    return ratios
        """)
        reg = load_plugins(tmp_path)
        result = reg.run_ratios_hooks({}, {})
        assert result["class_ratio"] == 123


# ---------------------------------------------------------------------------
# PluginBase ABC
# ---------------------------------------------------------------------------

class TestPluginBase:
    def test_default_on_extract_returns_state(self):
        class NullPlugin(PluginBase):
            pass

        p = NullPlugin()
        state = {"x": 1}
        result = p.on_extract(state)
        assert result == state

    def test_default_on_ratios_returns_ratios(self):
        class NullPlugin(PluginBase):
            pass

        p = NullPlugin()
        ratios = {"y": 2}
        result = p.on_ratios({}, ratios)
        assert result == ratios

    def test_default_on_report_returns_lines(self):
        class NullPlugin(PluginBase):
            pass

        p = NullPlugin()
        lines = ["a", "b"]
        result = p.on_report(lines, {})
        assert result == lines
