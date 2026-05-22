# src/prime/tools/annotation_tools.py
"""
PDF Annotation / Provenance Visualization.

Produces an annotated copy of the source PDF where every extracted financial
value is highlighted in colour-coded boxes, with a tooltip showing:
  • metric name  • extracted value  • confidence

Colour scheme (PyMuPDF colour tuples, RGB 0-1):
  🟢 P&L items        green   (0.0, 0.8, 0.4)
  🔵 Balance sheet    blue    (0.2, 0.6, 1.0)
  🟠 Cash flow        orange  (1.0, 0.6, 0.1)
  ⚪ Other            grey    (0.7, 0.7, 0.7)
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import fitz  # PyMuPDF

from prime.core.logging import get_logger

log = get_logger("annotation")

# ---------------------------------------------------------------------------
# Metric → statement-type bucket mapping
# ---------------------------------------------------------------------------
_PNL_METRICS = {
    "revenue_from_operations", "other_income", "total_income",
    "ebitda", "ebit", "finance_costs", "profit_before_tax",
    "tax_expense", "profit_after_tax", "depreciation",
}
_BS_METRICS = {
    "total_assets", "total_equity", "total_borrowings",
    "current_assets", "current_liabilities",
}
_CF_METRICS = {
    "net_cash_from_operating", "net_cash_from_investing",
    "net_cash_from_financing", "net_increase_cash", "cash_end_period",
}

_COLOURS: Dict[str, Tuple[float, float, float]] = {
    "pnl":    (0.0, 0.75, 0.4),
    "bs":     (0.2, 0.55, 1.0),
    "cf":     (1.0, 0.55, 0.1),
    "other":  (0.7, 0.7,  0.7),
}


def _metric_colour(metric: str) -> Tuple[float, float, float]:
    if metric in _PNL_METRICS:
        return _COLOURS["pnl"]
    if metric in _BS_METRICS:
        return _COLOURS["bs"]
    if metric in _CF_METRICS:
        return _COLOURS["cf"]
    return _COLOURS["other"]


# ---------------------------------------------------------------------------
# Table-bbox lookup helpers
# ---------------------------------------------------------------------------

def _load_tables_bbox(extract_dir: Path) -> Dict[str, List[float]]:
    """
    Load table bounding boxes from tables_bbox.json if it exists.
    Returns {csv_filename: [x0, y0, x1, y1]}.
    """
    bbox_path = extract_dir / "tables_bbox.json"
    if bbox_path.exists():
        try:
            return json.loads(bbox_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {}


def _page_from_table_filename(filename: str) -> int:
    """Extract 1-based page number from a CSV filename like page_023_table_01.csv."""
    import re
    m = re.search(r"page_(\d+)", filename)
    return int(m.group(1)) if m else 1


# ---------------------------------------------------------------------------
# Core annotation function
# ---------------------------------------------------------------------------

def annotate_pdf(
    source_pdf: Path,
    extract_dir: Path,
    output_pdf: Optional[Path] = None,
) -> Path:
    """
    Produce an annotated PDF copy.

    Args:
        source_pdf:  Original PDF path.
        extract_dir: Directory produced by parse_pdf (contains financials.json, tables_bbox.json).
        output_pdf:  Where to write the annotated PDF.  Defaults to
                     `extract_dir / "<stem>_annotated.pdf"`.

    Returns:
        Path to the annotated PDF.
    """
    source_pdf = Path(source_pdf)
    extract_dir = Path(extract_dir)

    if output_pdf is None:
        output_pdf = extract_dir / f"{source_pdf.stem}_annotated.pdf"

    # ── Load financials ────────────────────────────────────────────────────
    fin_path = extract_dir / "financials.json"
    if not fin_path.exists():
        raise FileNotFoundError(f"financials.json not found in {extract_dir}")
    fin_data: Dict = json.loads(fin_path.read_text(encoding="utf-8"))

    tables_bbox = _load_tables_bbox(extract_dir)

    # ── Build provenance index:  page_number → list of annotation dicts ───
    # An annotation dict: {metric, period, value, unit, confidence, bbox, source_table}
    page_annotations: Dict[int, List[dict]] = {}

    unit = fin_data.get("unit", "")
    for period, period_obj in fin_data.get("data", {}).items():
        for metric, ev in period_obj.items():
            if not isinstance(ev, dict):
                continue
            pg = ev.get("source_page")
            if not pg:
                # Fallback: derive page from source_table filename
                src_table = ev.get("source_table", "")
                pg = _page_from_table_filename(src_table) if src_table else None
            if not pg:
                continue

            pg = int(pg)
            entry = {
                "metric": metric,
                "period": period,
                "value": ev.get("value"),
                "unit": ev.get("unit", unit),
                "confidence": ev.get("confidence", 0.0),
                "source_table": ev.get("source_table", ""),
            }
            page_annotations.setdefault(pg, []).append(entry)

    if not page_annotations:
        log.warning("No source-page provenance found in financials.json – annotations may be sparse.")

    # ── Open PDF and annotate ─────────────────────────────────────────────
    doc = fitz.open(str(source_pdf))

    for page_num_1based, annotations in page_annotations.items():
        page_idx = page_num_1based - 1
        if page_idx < 0 or page_idx >= doc.page_count:
            continue
        page = doc.load_page(page_idx)
        page_rect = page.rect

        # Group annotations by source_table to avoid duplicate boxes
        tables_done: Dict[str, fitz.Rect] = {}

        # Try to get bbox from tables_bbox index first
        for ann in annotations:
            src_table = ann["source_table"]
            colour = _metric_colour(ann["metric"])

            if src_table and src_table in tables_bbox:
                # We have a precise bbox
                b = tables_bbox[src_table]
                rect = fitz.Rect(b[0], b[1], b[2], b[3])
            elif src_table and src_table not in tables_done:
                # No bbox: highlight a thin strip in the lower portion of the page
                # using a sequential stacking approach so multiple tables don't overlap
                slot = len(tables_done)
                strip_h = 18.0
                y0 = page_rect.height - 40 - slot * (strip_h + 4)
                y1 = y0 + strip_h
                rect = fitz.Rect(30, max(y0, 20), page_rect.width - 30, y1)
            else:
                # Already drawn for this table on this page, just update tooltip later
                rect = tables_done.get(src_table)
                if rect is None:
                    continue

            if src_table and src_table not in tables_done:
                tables_done[src_table] = rect
                # Draw a translucent highlight rectangle
                hl = page.add_highlight_annot(rect) if False else None  # highlights need quads

                # Use a rectangle annotation (border only, no fill to stay readable)
                annot = page.add_rect_annot(rect)
                annot.set_colors(stroke=colour, fill=None)
                annot.set_border(width=1.5)
                annot.update()

            # Add a text annotation (popup tooltip) for each metric
            label = ann["metric"].replace("_", " ").title()
            val_str = f"{ann['value']:,.2f}" if isinstance(ann["value"], (int, float)) else "—"
            conf_pct = f"{ann['confidence']*100:.0f}%"
            info = f"{label}: {val_str} {ann['unit']}\nPeriod: {ann['period']}\nConfidence: {conf_pct}"

            # Place tooltip anchor near the top-left of the rect
            tip_rect = fitz.Rect(rect.x0, rect.y0 - 5, rect.x0 + 10, rect.y0 + 5)
            tip_rect = tip_rect & page_rect  # clip to page
            if not tip_rect.is_empty:
                tip_annot = page.add_text_annot(tip_rect.tl, info)
                tip_annot.set_colors(stroke=colour)
                tip_annot.update()

    # ── Legend on page 1 ─────────────────────────────────────────────────
    if doc.page_count > 0:
        p0 = doc.load_page(0)
        legend_items = [
            ("P&L Items",      _COLOURS["pnl"]),
            ("Balance Sheet",  _COLOURS["bs"]),
            ("Cash Flow",      _COLOURS["cf"]),
        ]
        x = 20.0
        y = 20.0
        for label, col in legend_items:
            r = fitz.Rect(x, y, x + 14, y + 8)
            la = p0.add_rect_annot(r)
            la.set_colors(stroke=col, fill=col)
            la.set_border(width=0.5)
            la.update()
            p0.insert_text((x + 17, y + 7), label, fontsize=7, color=(0, 0, 0))
            x += 90

    # ── Save ─────────────────────────────────────────────────────────────
    output_pdf = Path(output_pdf)
    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_pdf), garbage=4, deflate=True)
    doc.close()

    log.info("Annotated PDF saved: %s", output_pdf)
    return output_pdf
