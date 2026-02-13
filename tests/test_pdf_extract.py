from pathlib import Path

import fitz

from prime.tools.pdf_tools import parse_pdf


def test_parse_pdf_extracts_text(tmp_path: Path):
    # create a tiny PDF
    pdf_path = tmp_path / "sample.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Hello PRIME PDF")
    doc.save(str(pdf_path))
    doc.close()

    out_dir = tmp_path / "out"
    res = parse_pdf(pdf_path, out_dir)

    assert res.text_path.exists()
    text = res.text_path.read_text(encoding="utf-8")
    assert "Hello PRIME PDF" in text
    assert res.meta_path.exists()
