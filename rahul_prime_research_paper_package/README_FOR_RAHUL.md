# PRIME Research Paper Package

This folder contains the compiled Springer-style research paper draft and the LaTeX source used to generate it.

## Main Files

- `main.pdf` - compiled PDF draft.
- `main.tex` - unified Springer LaTeX manuscript. It does not use separate section `\input{...}` files.
- `sn-bibliography.bib` - bibliography database used by the manuscript.
- `sn-jnl.cls` and `sn-*.bst` files - Springer Nature template support files needed for compilation.

## Compile Command

Use pdfLaTeX and BibTeX:

```bash
pdflatex main.tex
bibtex main
pdflatex main.tex
pdflatex main.tex
```

On Overleaf, set `main.tex` as the main file and compiler as `pdfLaTeX`.

## Final Submission Notes

The declarations section has been completed with the following statements:

- Funding: no funding was received.
- Code availability: the PRIME project source code is publicly available in the project repository.
- Author contributions: Rahul Samajpati is the main author and led implementation, repository preparation, analysis, and manuscript drafting; Dr. Divya Thakur provided academic supervision, methodological guidance, and manuscript review.
- Acknowledgements: fill this only if anyone else needs to be acknowledged.

## Notes

- The paper is framed as an artifact-centered repository-level case study.
- It does not claim benchmark accuracy, production-grade performance, user-study validation, or legal compliance certification.
- Appendix A is kept as a compact reproducibility/evidence index.
- The PDF currently compiles successfully locally.
