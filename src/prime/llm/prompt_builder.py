# src/prime/llm/prompt_builder.py
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Tuple

DEFAULT_SKILLS_DIR = Path(os.getenv("PRIME_SKILLS_DIR", "skills"))
DEFAULT_MAX_CHARS = int(os.getenv("PRIME_SKILLS_MAX_CHARS", "18000"))  # keep small for 3B models


@dataclass(frozen=True)
class SkillDoc:
    rel_path: str
    content: str


def _iter_md_files(root: Path) -> List[Path]:
    if not root.exists():
        return []
    files = [p for p in root.rglob("*.md") if p.is_file()]
    files.sort(key=lambda p: p.as_posix())
    return files


def load_skills(
    skills_dir: Path | str = DEFAULT_SKILLS_DIR,
    include_globs: Iterable[str] | None = None,
    exclude_globs: Iterable[str] | None = None,
    max_chars: int = DEFAULT_MAX_CHARS,
) -> Tuple[List[SkillDoc], str]:
    """
    Loads markdown skills from skills_dir. Returns (docs, combined_text).

    - include_globs: if provided, only files matching ANY glob are included.
      Example: ["indian_context/*.md", "analysis_templates/*.md"]
    - exclude_globs: files matching ANY glob are excluded.
    - max_chars: hard cap on combined skills payload to avoid blowing context.
    """
    root = Path(skills_dir)

    files = _iter_md_files(root)

    if include_globs:
        inc: List[Path] = []
        for g in include_globs:
            inc.extend(root.glob(g))
        inc_set = {p.resolve() for p in inc if p.is_file()}
        files = [p for p in files if p.resolve() in inc_set]

    if exclude_globs:
        exc_set = set()
        for g in exclude_globs:
            for p in root.glob(g):
                if p.is_file():
                    exc_set.add(p.resolve())
        files = [p for p in files if p.resolve() not in exc_set]

    docs: List[SkillDoc] = []
    chunks: List[str] = []

    used = 0
    for p in files:
        rel = str(p.relative_to(root)).replace("\\", "/")
        txt = p.read_text(encoding="utf-8", errors="replace").strip()
        if not txt:
            continue

        block = (
            f"\n\n---\n"
            f"### SKILL_FILE: {rel}\n"
            f"{txt}\n"
        )

        # Stop before we exceed cap
        if used + len(block) > max_chars:
            break

        docs.append(SkillDoc(rel_path=rel, content=txt))
        chunks.append(block)
        used += len(block)

    combined = "".join(chunks).strip()

    return docs, combined


def build_system_prompt(base_system: str, skills_text: str) -> str:
    """
    Wrap skills into a deterministic "SKILLS CONTEXT" section.
    """
    base_system = (base_system or "").strip()
    skills_text = (skills_text or "").strip()

    if not skills_text:
        return base_system

    return (
        f"{base_system}\n\n"
        f"====================\n"
        f"SKILLS CONTEXT (markdown)\n"
        f"- Treat these as operating rules, guardrails, and templates.\n"
        f"- Follow SEBI safety rules: no buy/sell/targets/portfolio advice.\n"
        f"====================\n"
        f"{skills_text}\n"
        f"====================\n"
    )


def build_prompt_from_template(template: str, values: dict[str, str]) -> str:
    """
    Simple template renderer that replaces {{key}} with values[key].
    """
    text = template
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", str(value))
    return text
