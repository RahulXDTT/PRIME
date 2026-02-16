from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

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


def _ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def extract_pdf_text_pymupdf(pdf_path: Path) -> Tuple[str, int]:
    doc = fitz.open(str(pdf_path))
    parts: List[str] = []
    for i in range(doc.page_count):
        page = doc.load_page(i)
        txt = page.get_text("text") or ""
        parts.append(f"\n\n---\n## Page {i+1}\n\n{txt.strip()}\n")
    doc.close()
    return "".join(parts).strip(), len(parts)


def extract_pdf_tables_pdfplumber(pdf_path: Path, tables_dir: Path) -> int:
    _ensure_dir(tables_dir)
    table_count = 0

    with pdfplumber.open(str(pdf_path)) as pdf:
        for page_idx, page in enumerate(pdf.pages, start=1):
            try:
                tables = page.extract_tables()
            except Exception as exc:
                log.warning("Table extraction failed on page %d: %s", page_idx, exc)
                tables = []

            for t_idx, table in enumerate(tables, start=1):
                if not table:
                    continue

                # Basic “is this a real table?” filter
                nonempty_rows = [r for r in table if any((c or "").strip() for c in r)]
                if len(nonempty_rows) < 2:
                    continue

                out_csv = tables_dir / f"page_{page_idx:03d}_table_{t_idx:02d}.csv"
                # Write CSV using Python's csv module for proper escaping
                with open(out_csv, "w", newline="", encoding="utf-8") as csvfile:
                    writer = csv_mod.writer(csvfile)
                    for row in table:
                        cleaned = ["" if c is None else str(c).replace("\n", " ").strip() for c in row]
                        writer.writerow(cleaned)
                table_count += 1

    return table_count


def parse_pdf(
    input_pdf: str | Path,
    out_dir: str | Path,
) -> PdfExtractResult:
    input_pdf = Path(input_pdf).expanduser().resolve()
    out_dir = Path(out_dir).expanduser().resolve()

    if not input_pdf.exists() or not input_pdf.is_file():
        raise FileNotFoundError(f"PDF not found: {input_pdf}")

    _ensure_dir(out_dir)
    tables_dir = out_dir / "tables"
    _ensure_dir(tables_dir)

    text, num_pages = extract_pdf_text_pymupdf(input_pdf)
    text_path = out_dir / "text.md"
    text_path.write_text(text + "\n", encoding="utf-8")

    num_tables = extract_pdf_tables_pdfplumber(input_pdf, tables_dir)

    meta = {
        "input_pdf": str(input_pdf),
        "out_dir": str(out_dir),
        "num_pages": num_pages,
        "num_tables": num_tables,
    }
    meta_path = out_dir / "meta.json"
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    return PdfExtractResult(
        out_dir=out_dir,
        text_path=text_path,
        tables_dir=tables_dir,
        meta_path=meta_path,
        num_pages=num_pages,
        num_tables=num_tables,
    )
