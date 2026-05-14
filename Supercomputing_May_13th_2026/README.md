# Supercomputing_May_13th_2026

Submission package for:

- **Conference:** International HPC Conference, Spain, July 2–9, 2026
- **Journal:** The Journal of Supercomputing (Springer, Q2, IF 3.3)

---

## Structure

```
Supercomputing_May_13th_2026/
├── README.md                          ← This file
├── CODE_REVIEW_AND_RESEARCH_REPORT.md ← Deep analysis of codebase + strengthening plan
│
├── manuscript/
│   ├── supercomputing_paper.tex       ← Full rewritten manuscript (svjour3 class)
│   ├── references.bib                 ← Bibliography (HPC/process mining focused)
│   ├── SUBMISSION_INFO.md             ← Journal details, checklist, positioning
│   └── COVER_LETTER.txt               ← Ready-to-use cover letter
│
├── poster/
│   └── poster.tex                     ← A0 portrait conference poster (beamerposter)
│
└── presentation/
    └── presentation.tex               ← 20-slide 16:9 Beamer presentation
```

---

## Quick Build

```bash
# Manuscript
cd manuscript
pdflatex supercomputing_paper.tex
bibtex supercomputing_paper
pdflatex supercomputing_paper.tex
pdflatex supercomputing_paper.tex

# Poster (requires beamerposter package)
cd poster
pdflatex poster.tex

# Presentation
cd presentation
pdflatex presentation.tex
pdflatex presentation.tex  # twice for TOC
```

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
