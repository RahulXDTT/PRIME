# PRIME Research Paper — Overleaf Ready

This folder contains a restructured Springer Nature LaTeX manuscript for Overleaf.

## Main file

Set `main.tex` as the Overleaf main document.

## Structure

- `main.tex` — preamble, package imports, and section inputs.
- `sections/00_frontmatter.tex` — title, authors, abstract, keywords, and `\maketitle`.
- `sections/01_introduction.tex` — introduction.
- `sections/02_background_related_work.tex` — related work.
- `sections/03_methodology.tex` — methodology.
- `sections/04_system_architecture.tex` — architecture, figures, and artifact table.
- `sections/05_implementation_analysis.tex` — implementation details, algorithm, RAG figure.
- `sections/06_evaluation.tex` — repository-level evaluation tables.
- `sections/07_discussion.tex` — discussion and future work.
- `sections/08_conclusion_and_declarations.tex` — conclusion, backmatter, acknowledgements, declarations.
- `appendices/a_repository_evidence_index.tex` — repository evidence appendix.
- `appendices/b_empirical_evaluation_protocol.tex` — proposed empirical evaluation protocol.
- `sn-bibliography.bib` — bibliography database.
- `sn-jnl.cls` and `sn-*.bst` — Springer Nature template support files.

## Overleaf settings

Use:

- Compiler: pdfLaTeX
- Bibliography: BibTeX
- Main document: `main.tex`

If Overleaf does not update references immediately, run Recompile twice after BibTeX finishes.

## Notes

The manuscript text has been split into section files for easier editing. Technical claims, labels, citations, tables, and figures are preserved from the revised manuscript draft.
