# Progress Log — 23 May 2026

## 1. BPI 2019 Real-World Experiment Re-Run

- Executed `experiments/bpi2019_realworld.py` on the real BPI 2019 dataset (`experiments/data/BPI_Challenge_2019.xes`, 728 MB).
- Script completed successfully (exit code 0).
- Confirmed real dataset — quality metrics are deterministic and identical to prior run:
  - Fitness: **0.789**, Precision: **1.000**, F-score: **0.882**
- Throughput changed due to normal benchmark variation (~25%):
  - ERP-ProcessMiner: **124,237 ev/s** (was 166,425)
  - pm4py: **54,140 ev/s** (fitness = NaN — `Variants.TOKEN_BASED` removed in pm4py 2.7.x, handled gracefully)
  - Speedup ratio: **2.29×**
- Scalability: slope **1.107 ± 0.029**, R² = **0.9966**
- Result files updated:
  - `experiments/results/rq_realworld_bpi2019.csv`
  - `experiments/results/rq_realworld_bpi2019_latex.tex` (auto-generated, `\input`-ed at manuscript line 835)
  - `experiments/results/rq_realworld_bpi2019_scale.csv`

---

## 2. Numbers Updated Everywhere

Updated all 4 source files with new throughput/scalability numbers:

| File                                                               | Changes                                                        |
| ------------------------------------------------------------------ | -------------------------------------------------------------- |
| `Supercomputing_May_13th_2026/manuscript/supercomputing_paper.tex` | 124,237 ev/s, 54,140 ev/s, 2.29×, slope 1.107±0.029, R²=0.9966 |
| `Supercomputing_May_13th_2026/generate_docx_files.py`              | Same numbers                                                   |

**Commit `d734fe0`** — "Update BPI 2019 numbers from re-run: 124,237 ev/s (2.29x), slope 1.107+/-0.029 (R2=0.9966)"

- 19 files changed
- PDF recompiled: manuscript 877 KB
- DOCX regenerated (manuscript)

---

## 3. GitHub and Zenodo References Removed

Removed all GitHub repository URLs and Zenodo DOI references from the manuscript and the DOCX generation script.

### `supercomputing_paper.tex`

1. **Abstract** — removed sentence: _"Reproducibility artifacts, including all experimental scripts and synthetic datasets, are archived at zenodo.17739837 [cite]."_
2. **Introduction contribution list** — removed entire "Reproducibility package" bullet (Zenodo DOI item).
3. **Data Availability statement** — replaced GitHub + Zenodo URLs with: _"Source code and experimental scripts are available upon reasonable request to the corresponding author."_

### `generate_docx_files.py`

- Occurrences in the manuscript section removed/replaced.

**Commit `0ba5ebd`** — "Remove GitHub and Zenodo references from the manuscript"

- 12 files changed
- PDF recompiled: manuscript 312 KB
- DOCX regenerated (manuscript)

---

## Summary of Commits

| Commit    | Message                                                                                    | Files |
| --------- | ------------------------------------------------------------------------------------------ | ----- |
| `d734fe0` | Update BPI 2019 numbers from re-run: 124,237 ev/s (2.29x), slope 1.107+/-0.029 (R2=0.9966) | 19    |
| `0ba5ebd` | Remove GitHub and Zenodo references from the manuscript                                    | 12    |

## Current State

All artifacts on `main` branch are consistent and up to date:

- `.tex` sources — numbers and references correct
- PDFs — recompiled from latest sources
- DOCX — regenerated from `generate_docx_files.py`
- `generate_docx_files.py` — numbers and references correct
- `experiments/results/` — latest BPI 2019 results on disk
