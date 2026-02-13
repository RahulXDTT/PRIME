from prime.llm.skill_router import select_skill_files


def test_router_always_includes_core():
    files = select_skill_files("hi")
    assert "indian_context/sebi_compliance.md" in files
    assert "indian_context/normalize_units.md" in files
    assert "indian_context/ind_as_rules.md" in files


def test_router_adds_ratio_defs():
    files = select_skill_files("Explain ROE and EBITDA margin")
    assert "analysis_templates/ratio_definitions.md" in files


def test_router_adds_excel_schema():
    files = select_skill_files("Generate an Excel model template")
    assert "analysis_templates/excel_model_schema.md" in files
