from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import hashlib

import csv as csv_mod
import fitz  # PyMuPDF
import pdfplumber

from prime.core.logging import get_logger

log = get_logger("pdf_tools")


@dataclass(frozen=True)
class PdfExtractResult:
    out_dir: Path
    text_path: Path
    tables_dir: Path
    meta_path: Path
    num_pages: int
    num_tables: int

    @property
    def text_md(self) -> Path:
        """Alias for text_path (used by AgentController)."""
        return self.text_path


def _ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def _hash_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute a stable SHA256 hash for the given file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _ocr_page_text(page: fitz.Page) -> str:
    """Perform OCR on a single page image."""
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        log.warning("OCR dependencies not found. Please run `pip install prime[ocr]` to use this feature.")
        return ""

    try:
        pix = page.get_pixmap(dpi=300)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        return pytesseract.image_to_string(img) or ""
    except Exception as e:
        log.error(f"An unexpected error occurred during OCR processing on page {page.number}: {e}")
        return ""


def extract_pdf_text_pymupdf(pdf_path: Path, use_ocr: bool = False) -> Tuple[str, int]:
    """Extract text from all pages of a PDF, with an optional OCR fallback."""
    doc = fitz.open(str(pdf_path))
    parts: List[str] = []
    for i in range(doc.page_count):
        page = doc.load_page(i)
        txt = page.get_text("text") or ""
        if use_ocr and not txt.strip():
            txt = _ocr_page_text(page)
        parts.append(f"\n\n---\n## Page {i+1}\n\n{txt.strip()}\n")
    doc.close()
    return "".join(parts).strip(), len(parts)


def extract_pdf_tables_pdfplumber(pdf_path: Path, tables_dir: Path) -> Tuple[int, Dict[str, List[float]]]:
    """
    Extract tables and their bounding boxes from a PDF.

    Returns:
        (table_count, bbox_index) where bbox_index maps CSV filename to [x0, y0, x1, y1].
    """
    _ensure_dir(tables_dir)
    table_count = 0
    bbox_index: Dict[str, List[float]] = {}

    with pdfplumber.open(str(pdf_path)) as pdf:
        for page_idx, page in enumerate(pdf.pages, start=1):
            try:
                table_objects = page.find_tables()
            except Exception as exc:
                log.warning("Table detection failed on page %d: %s", page_idx, exc)
                table_objects = []

            for t_idx, table_obj in enumerate(table_objects, start=1):
                try:
                    table = table_obj.extract()
                except Exception as exc:
                    log.warning("Table extraction failed on page %d table %d: %s", page_idx, t_idx, exc)
                    table = []

                if not table:
                    continue

                # Basic "is this a real table?" filter
                nonempty_rows = [r for r in table if any((c or "").strip() for c in r)]
                if len(nonempty_rows) < 2:
                    continue

                out_csv = tables_dir / f"page_{page_idx:03d}_table_{t_idx:02d}.csv"

                # Capture bounding box for annotation tool
                try:
                    bbox_index[out_csv.name] = list(table_obj.bbox)
                except Exception:
                    pass

                # Write CSV using Python's csv module for proper escaping
                with open(out_csv, "w", newline="", encoding="utf-8") as csvfile:
                    writer = csv_mod.writer(csvfile)
                    for row in table:
                        cleaned = ["" if c is None else str(c).replace("\n", " ").strip() for c in row]
                        writer.writerow(cleaned)
                table_count += 1

    return table_count, bbox_index

def parse_pdf(
    input_pdf: str | Path,
    out_dir: str | Path,
    use_ocr: bool = False,
) -> PdfExtractResult:
    input_pdf = Path(input_pdf).expanduser().resolve()
    out_dir = Path(out_dir).expanduser().resolve()

    if not input_pdf.exists() or not input_pdf.is_file():
        raise FileNotFoundError(f"PDF not found: {input_pdf}")

    _ensure_dir(out_dir)
    pdf_hash = _hash_file(input_pdf)

    # Cache: reuse extraction if hash matches and outputs exist
    meta_path = out_dir / "meta.json"
    text_path = out_dir / "text.md"
    tables_dir = out_dir / "tables"
    if meta_path.exists() and text_path.exists() and tables_dir.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if meta.get("pdf_hash") == pdf_hash:
                log.info(f"Cache hit for {input_pdf.name} (hash: {pdf_hash[:10]})")
                return PdfExtractResult(
                    out_dir=out_dir,
                    text_path=text_path,
                    tables_dir=tables_dir,
                    meta_path=meta_path,
                    num_pages=int(meta.get("num_pages", 0)),
                    num_tables=int(meta.get("num_tables", 0)),
                )
            else:
                log.info("Cache miss: PDF content has changed. Re-processing.")
        except (json.JSONDecodeError, OSError) as e:
            log.warning(f"Cache miss: Could not read or parse existing meta.json. Re-processing. Error: {e}")

    log.info(f"Starting PDF parsing for {input_pdf.name}")
    _ensure_dir(tables_dir)

    text, num_pages = extract_pdf_text_pymupdf(input_pdf, use_ocr=use_ocr)
    text_path = out_dir / "text.md"
    text_path.write_text(text + "\n", encoding="utf-8")

    num_tables, bbox_index = extract_pdf_tables_pdfplumber(input_pdf, tables_dir)

    # Persist bounding boxes for annotation tool
    bbox_path = out_dir / "tables_bbox.json"
    bbox_path.write_text(json.dumps(bbox_index, indent=2) + "\n", encoding="utf-8")

    meta = {
        "input_pdf": str(input_pdf),
        "out_dir": str(out_dir),
        "num_pages": num_pages,
        "num_tables": num_tables,
        "pdf_hash": pdf_hash,
        "ocr_enabled": bool(use_ocr),
    }
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    return PdfExtractResult(
        out_dir=out_dir,
        text_path=text_path,
        tables_dir=tables_dir,
        meta_path=meta_path,
        num_pages=num_pages,
        num_tables=num_tables,
    )
