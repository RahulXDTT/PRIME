# PRIME Research Paper Draft

This folder contains a partwise Springer Nature LaTeX draft.

## Files

- `main.tex` — Springer Nature entry point using `sn-jnl`.
- `sections/01_introduction.tex` — introduction and research question.
- `sections/02_background.tex` — scholarly background and citations.
- `sections/03_methodology.tex` — repository case-study methodology.
- `sections/04_architecture.tex` — system architecture and TikZ diagrams.
- `sections/05_implementation.tex` — implementation analysis and algorithm.
- `sections/06_evaluation.tex` — repository-level evaluation.
- `sections/07_discussion.tex` — trade-offs, threats, future work.
- `sections/08_conclusion.tex` — conclusion and declarations.
- `sections/09_appendix.tex` — file index and evaluation protocol.
- `references.bib` — BibTeX citations collected from web sources and known scholarly references.

## Compile

Install Springer Nature's `sn-jnl.cls` from the official template bundle, then run:

```bash
pdflatex main
bibtex main
pdflatex main
pdflatex main
```

LaTeX tooling is not installed in the current environment, so compilation was not executed here.
