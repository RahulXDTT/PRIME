# tests/test_prompt_builder.py
from pathlib import Path

from prime.llm.prompt_builder import load_skills, build_system_prompt


def test_load_skills_reads_md(tmp_path: Path):
    skills = tmp_path / "skills"
    (skills / "indian_context").mkdir(parents=True)
    (skills / "analysis_templates").mkdir(parents=True)

    (skills / "indian_context" / "a.md").write_text("# A\nRule A", encoding="utf-8")
    (skills / "analysis_templates" / "b.md").write_text("# B\nRule B", encoding="utf-8")

    docs, combined = load_skills(skills_dir=skills, max_chars=10_000)

    assert len(docs) == 2
    assert "SKILL_FILE: indian_context/a.md" in combined
    assert "SKILL_FILE: analysis_templates/b.md" in combined


def test_build_system_prompt_wraps():
    base = "Base"
    skills_text = "### SKILL_FILE: x.md\nhello"
    out = build_system_prompt(base, skills_text)
    assert "SKILLS CONTEXT" in out
    assert "Base" in out
    assert "x.md" in out
