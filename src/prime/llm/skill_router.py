from __future__ import annotations

import re
from typing import List


_ALWAYS = [
    "indian_context/sebi_compliance.md",
    "indian_context/normalize_units.md",
    "indian_context/ind_as_rules.md",
]

# simple keyword buckets → include specific skill files
_BUCKETS = [
    # ratios / definitions
    (
        re.compile(r"\b(roe|roa|roce|margin|ebitda|eps|pe\b|p\/e|pb\b|p\/b|debt|equity|leverage|ratio)\b", re.I),
        ["analysis_templates/ratio_definitions.md"],
    ),
    # reports / writeups
    (
        re.compile(r"\b(report|write[- ]?up|summary|analysis|explain|breakdown|pros|cons)\b", re.I),
        ["analysis_templates/report_format.md"],
    ),
    # excel/model building
    (
        re.compile(r"\b(excel|xlsx|model|financial model|projection|template|openpyxl)\b", re.I),
        ["analysis_templates/excel_model_schema.md"],
    ),
    # SEC / US filings
    (
        re.compile(r"\b(10-k|10-q|20-f|sec(\s+filing)?|us\s+gaap|annual\s+report.*sec)\b", re.I),
        ["global_context/sec_10k_rules.md", "global_context/normalize_units_global.md"],
    ),
    # IFRS
    (
        re.compile(r"\b(ifrs|iasb|ias\s+\d+|international\s+financial\s+reporting)\b", re.I),
        ["global_context/ifrs_rules.md", "global_context/normalize_units_global.md"],
    ),
]


def select_skill_files(user_prompt: str) -> List[str]:
    """
    Returns a deterministic list of relative skill file paths to load.
    Always includes SEBI/India context, then adds templates based on keywords.
    """
    p = (user_prompt or "").strip()

    selected = list(_ALWAYS)
    for pattern, files in _BUCKETS:
        if pattern.search(p):
            for f in files:
                if f not in selected:
                    selected.append(f)

    return selected


def select_skill_files_for_format(report_format: str) -> List[str]:
    """
    Return skill files appropriate for an auto-detected report format.
    Called from the pipeline when a non-Indian format is detected.
    """
    from prime.tools.report_format import get_skill_files_for_format, ReportFormat
    try:
        fmt = ReportFormat(report_format)
    except ValueError:
        return []
    return get_skill_files_for_format(fmt)
