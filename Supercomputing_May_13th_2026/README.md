# Supercomputing_May_13th_2026

Submission package for **The Journal of Supercomputing** (Springer Nature).
The files in `manuscript/` are the version submitted on 22 September 2026.

---

## Structure

```
Supercomputing_May_13th_2026/
├── README.md                          ← This file
├── CODE_REVIEW_AND_RESEARCH_REPORT.md ← Deep analysis of codebase + strengthening plan
├── authors.md                         ← Author details
│
└── manuscript/
    ├── supercomputing_paper.tex       ← Manuscript (Springer Nature sn-jnl class)
    ├── supercomputing_paper.pdf       ← Compiled manuscript
    ├── references.bib                 ← Bibliography
    ├── rq_realworld_bpi2019_latex.tex ← BPI Challenge 2019 results table (\input by the manuscript)
    ├── Figures/                       ← Figures used by the manuscript
    ├── sn-jnl.cls, sn-*.bst           ← Springer Nature LaTeX template files
    ├── coverletter.tex / .pdf         ← Cover letter as submitted
    ├── COVER_LETTER.txt               ← Plain-text copy of the cover letter
    ├── SUBMISSION_INFO.md             ← Journal details, checklist, positioning
    └── rev_0/                         ← Earlier draft (svjour3 template), kept for reference
```

---

## Quick Build

```bash
cd manuscript
pdflatex supercomputing_paper.tex
bibtex supercomputing_paper
pdflatex supercomputing_paper.tex
pdflatex supercomputing_paper.tex

pdflatex coverletter.tex
```

Requires a TeX Live installation with the LaTeX extra, science and font packages
(for example `texlive-latex-extra`, `texlive-science`, `texlive-fonts-recommended`, `cm-super`).

---

## Key Reframing (vs. Previous Rejected Versions)

| Dimension          | SPE (Wiley) — Rejected                   | Journal of Supercomputing (This version)                        |
| ------------------ | ---------------------------------------- | --------------------------------------------------------------- |
| Framing            | "Accessibility for developing countries" | "Scalable, efficient ERP analytics pipeline"                    |
| Core claim         | 8.8% code reduction                      | $O(n\log n)$ time, $O(n)$ space, 34.9% memory reduction         |
| Target audience    | Educators, ICT4D practitioners           | Cloud/HPC engineers, data pipeline architects                   |
| Novel contribution | Declarative config interface             | Formal complexity theorems + empirical benchmarks at 50K events |
| Evaluation         | 4 RQs on synthetic P2P (up to 2K cases)  | Throughput, memory, scalability to 50K events, noise analysis   |

---

## Critical Issues to Fix Before Final Submission

See `CODE_REVIEW_AND_RESEARCH_REPORT.md` for full details. Most urgent:

1. **Replace fabricated fitness values** in `experiments/comparative_study.py`
   (lines 97–99 use `random.uniform()` instead of actual conformance calculation)
2. **Fix token replay bug** in `src/erp_processminer/conformance/token_replay.py`
   (produced/consumed counted in pre-pass instead of during replay)
3. **Run 50K-event benchmarks** to verify throughput claims
