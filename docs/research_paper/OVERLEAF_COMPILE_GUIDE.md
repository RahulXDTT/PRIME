# How to Compile the PRIME Research Paper on Overleaf

## Why your ZIP probably did not compile

The main file `main.tex` uses this Springer Nature class:

```tex
\documentclass[sn-mathphys-num]{sn-jnl}
```

That means Overleaf needs the file `sn-jnl.cls`. The current research paper folder does not include `sn-jnl.cls`, so Overleaf will usually stop with an error like:

```text
LaTeX Error: File `sn-jnl.cls' not found.
```

A second common issue is ZIP structure. If you zipped the parent folder, Overleaf may not automatically choose `main.tex` as the main document.

---

## Option A — Correct Springer Nature compilation

Use this option if you want the Springer format.

### Steps

1. Download the official Springer Nature LaTeX template package.
2. Create a new Overleaf project.
3. Upload these PRIME files:
   - `main.tex`
   - `references.bib`
   - the full `sections/` folder
4. Upload the Springer template files too, especially:
   - `sn-jnl.cls`
   - any `.bst`, `.clo`, `.bbx`, `.cbx`, or support files included with the Springer template bundle
5. In Overleaf, click **Menu**.
6. Set **Main document** to:
   - `main.tex`
7. Set compiler to:
   - `pdfLaTeX`
8. Click **Recompile**.

### Correct Overleaf file layout

```text
main.tex
references.bib
sn-jnl.cls
sections/
  01_introduction.tex
  02_background.tex
  03_methodology.tex
  04_architecture.tex
  05_implementation.tex
  06_evaluation.tex
  07_discussion.tex
  08_conclusion.tex
  09_appendix.tex
```

Do not put everything inside an extra nested folder unless you manually set the main file path correctly.

---

## Option B — Immediate PDF compilation without Springer class

Use this option if you only need a PDF quickly.

I added a fallback file:

```text
main_overleaf_article.tex
```

This does not require `sn-jnl.cls`. It uses the standard LaTeX `article` class.

### Steps

1. Upload the research paper folder to Overleaf.
2. In Overleaf, click **Menu**.
3. Set **Main document** to:
   - `main_overleaf_article.tex`
4. Set compiler to:
   - `pdfLaTeX`
5. Click **Recompile**.

This should compile more easily, but it is not the final Springer Nature layout.

---

## Recommended workflow

1. First compile `main_overleaf_article.tex` to confirm the content, citations, diagrams, and bibliography work.
2. Then compile `main.tex` after adding the official Springer `sn-jnl.cls` file.
3. Use `main.tex` for final Springer-style submission.

---

## If citations show as question marks

Click **Recompile** twice or use Overleaf's full build. BibTeX references often need multiple compilation passes.

---

## If TikZ diagrams fail

Check that Overleaf compiler is `pdfLaTeX`. The paper uses TikZ diagrams, so avoid plain LaTeX/DVI compilation.

---

## If Overleaf says no main file found

Go to **Menu → Main document** and manually choose either:

- `main.tex` for Springer format, or
- `main_overleaf_article.tex` for quick PDF format.
