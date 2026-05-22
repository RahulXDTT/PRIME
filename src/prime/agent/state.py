# src/prime/agent/state.py
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional


class StepType(str, Enum):
    PARSE_PDF = "parse_pdf"
    STRUCTURE_FINANCIALS = "structure_financials"  # NEW: extract key numbers
    SANDBOX_COMPUTE = "sandbox_compute"
    WRITE_REPORT = "write_report"
    GENERATE_EXCEL = "generate_excel"


@dataclass(frozen=True)
class PlanStep:
    step_type: StepType
    note: str = ""


@dataclass
class AgentConfig:
    run_sandbox: bool = True
    generate_excel: bool = False  # keep False until you want it on by default
    use_ocr: bool = False
    report_format: Optional[str] = None  # "indian" | "us_sec" | "ifrs" | None (auto-detect)


@dataclass
class AgentInputs:
    pdf_path: Path
    company: Optional[str] = None
    extracts_out_dir: Optional[Path] = None
    reports_out_dir: Path = Path("data/outputs/reports")
    excels_out_dir: Path = Path("data/outputs/excels")


@dataclass
class AgentState:
    inputs: AgentInputs
    config: AgentConfig = field(default_factory=AgentConfig)

    # populated during run
    extract_dir: Optional[Path] = None
    text_md: Optional[Path] = None
    tables_dir: Optional[Path] = None
    meta_json: Optional[Path] = None

    # NEW: structured financials
    financials_json: Optional[Path] = None
    ratios_json: Optional[Path] = None
    tables_index_json: Optional[Path] = None
    financials_data: Dict[str, Any] = field(default_factory=dict)
    ratios_data: Dict[str, Any] = field(default_factory=dict)

    sandbox_metrics: Dict[str, Any] = field(default_factory=dict)

    report_md: Optional[Path] = None
    excel_xlsx: Optional[Path] = None

    plan: List[PlanStep] = field(default_factory=list)
