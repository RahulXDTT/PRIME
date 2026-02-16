# tests/test_agent_controller.py
from pathlib import Path

import fitz

from prime.agent.controller import AgentController
from prime.agent.state import AgentInputs, AgentState, AgentConfig


def _make_pdf(path: Path, text: str = "Hello PRIME") -> None:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    doc.save(str(path))
    doc.close()


def _make_pdf_with_table(path: Path) -> None:
    """Create a PDF with financial-like text that can trigger table extraction."""
    doc = fitz.open()
    page = doc.new_page()
    # Add financial statement-like text
    text = """
    FINANCIAL STATEMENTS
    (₹ in Crores)
    
    Revenue from Operations: 16,897
    Profit After Tax: 2,390
    Total Assets: 8,979
    Total Equity: 2,459
    """
    page.insert_text((72, 72), text)
    doc.save(str(path))
    doc.close()


def test_agent_controller_end_to_end(tmp_path: Path):
    pdf_path = tmp_path / "sample.pdf"
    _make_pdf(pdf_path, "Hello PRIME PDF")

    extracts_out = tmp_path / "extracts"
    reports_out = tmp_path / "reports"
    excels_out = tmp_path / "excels"

    state = AgentState(
        inputs=AgentInputs(
            pdf_path=pdf_path,
            company="TESTCO",
            extracts_out_dir=extracts_out,
            reports_out_dir=reports_out,
            excels_out_dir=excels_out,
        ),
        config=AgentConfig(run_sandbox=False, generate_excel=True),  # Disable sandbox for faster tests
    )

    res = AgentController().run(state)

    # Basic outputs exist
    assert res.extract_dir.exists()
    assert (res.extract_dir / "text.md").exists()
    assert (res.extract_dir / "meta.json").exists()
    
    # New: financials.json should be created
    assert res.financials_json is not None
    assert res.financials_json.exists()
    
    # New: ratios.json should be created
    assert res.ratios_json is not None
    assert res.ratios_json.exists()
    
    # Report exists
    assert res.report_md.exists()
    
    # Excel exists
    assert res.excel_xlsx is not None and res.excel_xlsx.exists()


def test_report_contains_key_sections(tmp_path: Path):
    """Verify report contains required sections."""
    pdf_path = tmp_path / "sample.pdf"
    _make_pdf_with_table(pdf_path)
    
    extracts_out = tmp_path / "extracts"
    reports_out = tmp_path / "reports"
    
    state = AgentState(
        inputs=AgentInputs(
            pdf_path=pdf_path,
            company="TestCorp",
            extracts_out_dir=extracts_out,
            reports_out_dir=reports_out,
        ),
        config=AgentConfig(run_sandbox=False, generate_excel=False),
    )
    
    res = AgentController().run(state)
    
    report_content = res.report_md.read_text(encoding="utf-8")
    
    # Required sections
    assert "PRIME" in report_content and "Financial Analysis Report" in report_content
    assert "SEBI Compliance Notice" in report_content
    assert "Educational only. Not investment advice." in report_content
    assert "Income Statement" in report_content or "No income statement" in report_content
    assert "Financial Ratios" in report_content
    assert "Disclaimer" in report_content
    assert "TestCorp" in report_content


def test_excel_has_populated_sheets(tmp_path: Path):
    """Verify Excel has expected sheets with data."""
    pdf_path = tmp_path / "sample.pdf"
    _make_pdf_with_table(pdf_path)
    
    extracts_out = tmp_path / "extracts"
    excels_out = tmp_path / "excels"
    
    state = AgentState(
        inputs=AgentInputs(
            pdf_path=pdf_path,
            company="TestCorp",
            extracts_out_dir=extracts_out,
            excels_out_dir=excels_out,
        ),
        config=AgentConfig(run_sandbox=False, generate_excel=True),
    )
    
    res = AgentController().run(state)
    
    from openpyxl import load_workbook
    wb = load_workbook(res.excel_xlsx)
    
    # Check sheets exist
    sheet_names = wb.sheetnames
    assert "Inputs" in sheet_names
    assert "Ratios" in sheet_names
    assert "Summary" in sheet_names
    
    # Check Summary sheet has disclaimer
    summary = wb["Summary"]
    summary_text = " ".join(
        str(cell.value or "") for row in summary.iter_rows() for cell in row
    )
    assert "Educational only" in summary_text


def test_plan_includes_structure_financials_step(tmp_path: Path):
    """Verify the plan includes the new STRUCTURE_FINANCIALS step."""
    pdf_path = tmp_path / "sample.pdf"
    _make_pdf(pdf_path)
    
    state = AgentState(
        inputs=AgentInputs(
            pdf_path=pdf_path,
            company="Test",
            extracts_out_dir=tmp_path / "extracts",
        ),
        config=AgentConfig(run_sandbox=False, generate_excel=False),
    )
    
    controller = AgentController()
    controller.build_plan(state)
    
    step_types = [s.step_type.value for s in state.plan]
    
    assert "parse_pdf" in step_types
    assert "structure_financials" in step_types
    assert "write_report" in step_types
    
    # structure_financials should come after parse_pdf
    parse_idx = step_types.index("parse_pdf")
    struct_idx = step_types.index("structure_financials")
    assert struct_idx > parse_idx
