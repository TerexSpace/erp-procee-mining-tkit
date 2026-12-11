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

## Reproducing the results (revision 1)

From the repository root, with the package and `pm4py` installed:

```bash
python experiments/revision_r1.py all            # timing, memory, quality, workflows, loc, bpi
python experiments/revision_r1.py bpi_scaling    # BPI 2019 case subsets
python experiments/revision_r1_figures.py        # scaling slopes and Figure 2
python experiments/architecture_figure.py        # Figure 1
python experiments/bpi2019_filter_stats.py <BPI_Challenge_2019.xes>   # counts before and after the filter
```

Results are written to `experiments/results/revision1/`, together with the
software versions and machine they were measured on (`environment.json`).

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

## Code Review Items

See `CODE_REVIEW_AND_RESEARCH_REPORT.md` for full details.

1. ✅ Closed — placeholder fitness values in `experiments/comparative_study.py`
   replaced with values computed by the toolkit's conformance check
2. ⏳ Open — token replay in `src/erp_processminer/conformance/token_replay.py`
   counts produced/consumed tokens in a pre-pass instead of during replay
3. ✅ Closed — benchmarks extended beyond 50K events
