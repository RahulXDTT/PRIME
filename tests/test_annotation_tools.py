# tests/test_annotation_tools.py
"""Unit tests for annotation_tools.py."""
from __future__ import annotations

import json
import re
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock, patch, call

import pytest

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _fake_fitz():
    """Return a minimal fake `fitz` module so we don't need PyMuPDF installed."""
    fitz = types.ModuleType("fitz")

    class FakeAnnot:
        def set_colors(self, **kw):
            pass
        def set_info(self, **kw):
            pass
        def set_border(self, **kw):
            pass
        def update(self):
            pass

    class FakePage:
        def __init__(self, rect):
            self.rect = rect
            self.annots = []

        def add_rect_annot(self, rect):
            a = FakeAnnot()
            self.annots.append(a)
            return a

        def add_text_annot(self, point, content, icon="Note"):
            a = FakeAnnot()
            self.annots.append(a)
            return a

        def add_highlight_annot(self, rect):
            a = FakeAnnot()
            self.annots.append(a)
            return a

        def insert_text(self, point, text, **kw):
            pass

        def get_text(self, *a, **kw):
            return ""

    class FakeRect:
        def __init__(self, x0=0, y0=0, x1=595, y1=842):
            self.x0 = float(x0)
            self.y0 = float(y0)
            self.x1 = float(x1)
            self.y1 = float(y1)
            self.width = self.x1 - self.x0
            self.height = self.y1 - self.y0

        @property
        def tl(self):
            return FakePoint(self.x0, self.y0)

        @property
        def tr(self):
            return FakePoint(self.x1, self.y0)

        @property
        def bl(self):
            return FakePoint(self.x0, self.y1)

        @property
        def br(self):
            return FakePoint(self.x1, self.y1)

        def __and__(self, other):
            return self  # intersection returns self for simplicity

        def __bool__(self):
            return True

        @property
        def is_empty(self):
            return False

    class FakePoint:
        def __init__(self, *args):
            pass

    class FakeDoc:
        def __init__(self, path=None):
            self._pages = [FakePage(FakeRect(0, 0, 595, 842)) for _ in range(5)]

        def __len__(self):
            return len(self._pages)

        def __getitem__(self, idx):
            return self._pages[idx]

        def load_page(self, n):
            return self._pages[n]

        @property
        def page_count(self):
            return len(self._pages)

        def save(self, path, **kw):
            Path(path).write_bytes(b"%PDF-1.4 fake")

        def close(self):
            pass

    fitz.open = lambda path: FakeDoc(path)
    fitz.Rect = FakeRect
    fitz.Point = FakePoint
    fitz.PDF_ANNOT_SQUARE = 4

    return fitz


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def extract_dir(tmp_path):
    """Return a temp extract directory with minimal financials.json."""
    fin = {
        "company": "TestCo",
        "periods": ["FY2023"],
        "data": {
            "FY2023": {
                "revenue_from_operations": {
                    "value": 1000.0,
                    "unit": "Cr",
                    "confidence": 0.95,
                    "source_table": "page_002_table_01.csv",
                },
                "total_assets": {
                    "value": 5000.0,
                    "unit": "Cr",
                    "confidence": 0.90,
                    "source_table": "page_010_table_02.csv",
                },
            }
        },
    }
    (tmp_path / "financials.json").write_text(json.dumps(fin), encoding="utf-8")

    bbox = {
        "page_002_table_01.csv": [50.0, 100.0, 500.0, 300.0],
        "page_010_table_02.csv": [60.0, 200.0, 520.0, 400.0],
    }
    (tmp_path / "tables_bbox.json").write_text(json.dumps(bbox), encoding="utf-8")
    return tmp_path


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestPageFromTableFilename:
    def test_normal(self):
        from prime.tools.annotation_tools import _page_from_table_filename
        assert _page_from_table_filename("page_023_table_01.csv") == 23

    def test_leading_zeros(self):
        from prime.tools.annotation_tools import _page_from_table_filename
        assert _page_from_table_filename("page_001_table_03.csv") == 1

    def test_no_match_returns_1(self):
        from prime.tools.annotation_tools import _page_from_table_filename
        assert _page_from_table_filename("unknown.csv") == 1


class TestMetricColour:
    def test_pnl_metric(self):
        from prime.tools.annotation_tools import _metric_colour
        colour = _metric_colour("revenue_from_operations")
        assert colour == (0.0, 0.75, 0.4)

    def test_bs_metric(self):
        from prime.tools.annotation_tools import _metric_colour
        colour = _metric_colour("total_assets")
        assert colour == (0.2, 0.55, 1.0)

    def test_cf_metric(self):
        from prime.tools.annotation_tools import _metric_colour
        colour = _metric_colour("net_cash_from_operating")
        assert colour == (1.0, 0.55, 0.1)

    def test_unknown_metric(self):
        from prime.tools.annotation_tools import _metric_colour
        colour = _metric_colour("some_custom_metric")
        assert colour == (0.7, 0.7, 0.7)


class TestLoadTablesBbox:
    def test_loads_bbox_file(self, extract_dir):
        from prime.tools.annotation_tools import _load_tables_bbox
        bbox = _load_tables_bbox(extract_dir)
        assert "page_002_table_01.csv" in bbox
        assert bbox["page_002_table_01.csv"] == [50.0, 100.0, 500.0, 300.0]

    def test_missing_file_returns_empty(self, tmp_path):
        from prime.tools.annotation_tools import _load_tables_bbox
        assert _load_tables_bbox(tmp_path) == {}

    def test_corrupt_json_returns_empty(self, tmp_path):
        (tmp_path / "tables_bbox.json").write_text("{bad json", encoding="utf-8")
        from prime.tools.annotation_tools import _load_tables_bbox
        assert _load_tables_bbox(tmp_path) == {}


class TestAnnotatePdf:
    def test_produces_output_file(self, extract_dir, tmp_path):
        fake_fitz = _fake_fitz()
        source_pdf = tmp_path / "report.pdf"
        source_pdf.write_bytes(b"%PDF-1.4")

        with patch.dict(sys.modules, {"fitz": fake_fitz}):
            # Re-import to pick up mock
            import importlib
            import prime.tools.annotation_tools as mod
            importlib.reload(mod)

            out = mod.annotate_pdf(source_pdf, extract_dir)

        assert out.exists()
        assert out.name.endswith("_annotated.pdf")

    def test_default_output_path(self, extract_dir, tmp_path):
        fake_fitz = _fake_fitz()
        source_pdf = tmp_path / "my_report.pdf"
        source_pdf.write_bytes(b"%PDF-1.4")

        with patch.dict(sys.modules, {"fitz": fake_fitz}):
            import importlib
            import prime.tools.annotation_tools as mod
            importlib.reload(mod)

            out = mod.annotate_pdf(source_pdf, extract_dir)

        assert out.name == "my_report_annotated.pdf"
        assert out.parent == extract_dir

    def test_missing_financials_raises(self, tmp_path):
        fake_fitz = _fake_fitz()
        source_pdf = tmp_path / "report.pdf"
        source_pdf.write_bytes(b"%PDF-1.4")

        with patch.dict(sys.modules, {"fitz": fake_fitz}):
            import importlib
            import prime.tools.annotation_tools as mod
            importlib.reload(mod)

            with pytest.raises(FileNotFoundError, match="financials.json"):
                mod.annotate_pdf(source_pdf, tmp_path)
