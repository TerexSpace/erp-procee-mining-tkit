# SUBMISSION INFORMATION — Journal of Supercomputing (Springer)

# Based on conference contribution: HPC Spain, July 2–9, 2026

# Prepared: May 13, 2026

## Journal Details

| Field                | Value                                  |
| -------------------- | -------------------------------------- |
| Journal              | The Journal of Supercomputing          |
| Publisher            | Springer                               |
| ISSN Print           | 0920-8542                              |
| ISSN Online          | 1573-0484                              |
| Submission Portal    | https://www.editorialmanager.com/josc/ |
| LaTeX Template       | svjour3 (Springer)                     |
| Impact Factor (2024) | 3.3                                    |
| CiteScore (2024)     | 7.1                                    |
| Quartile             | Q2 Computer Science                    |
| Turnaround           | ~8 weeks first decision                |

## Article Type

Regular Research Article (post-conference extended version)

## Title

ERP-ProcessMiner: A Lightweight, Scalable Toolkit for High-Throughput Event Log
Mining from Enterprise Resource Planning Systems

## Subtitle

Linear Complexity Pipeline with 36% Lower Memory Footprint than State-of-the-Art

## Keywords (6)

1. Process mining
2. Event log extraction
3. ERP systems
4. Scalable algorithms
5. High-throughput data pipelines
6. Computational complexity

## Abstract Word Count

~280 words

## Manuscript Statistics

- Body text: ~7,500 words
- Figures: 4 (architecture, memory, scalability, discovery quality)
- Tables: 4 (LOC, throughput, memory, discovery quality)
- Algorithms: 1 (DFG construction)
- Theorems: 2 (time and space complexity)
- References: ~25

## Author

Almas Ospanov

- Email: a.ospanov@astanait.edu.kz
- ORCID: 0009-0004-3834-130X
- Affiliation 1: Astana IT University, School of Software Engineering
- Affiliation 2: L.N. Gumilyov Eurasian National University, Dept. of CS&SE

## Conference Connection

This paper extends a contribution presented at the International
High-Performance Computing Conference (HPC Spain 2026), July 2–9, 2026.
Journal submission adds: formal complexity proofs, extended benchmarks at
50,000 events, and noise-level discovery quality analysis.

## Cover Letter Template

See COVER_LETTER.md in this directory.

---

## Key Positioning vs. Previous Rejections

| Previous Venue | Rejection Reason                        | Fix Applied                                  |
| -------------- | --------------------------------------- | -------------------------------------------- |
| Wiley SPE      | Scope: "not sufficiently novel for SPE" | Reframed as HPC/scalable systems paper       |
| EJISDC         | ICT4D focus too narrow                  | Removed ICT4D framing entirely               |
| Computers & OR | Not an OR paper                         | Replaced with computational complexity angle |

## Critical Strengthening Actions for This Version

1. **Formal complexity theorems** (NEW) — Theorems 1 & 2 with proofs
2. **Extended scale** (NEW) — Added 10,000 and 50,000 event benchmarks
3. **Noise-level analysis** (NEW) — RQ4 now tests 0%, 15%, 30% noise
4. **F-score added** (NEW) — Combines fitness+precision for fairer comparison
5. **Streaming extension discussion** (NEW) — O(1) per-event online DFG
6. **HPC parallelism analysis** (NEW) — Amdahl's law speedup prediction
7. **Memory constant analysis** (NEW) — 0.84 vs 1.29 MB/1000 events

## Data Integrity Note

⚠️ IMPORTANT: The comparative_study.py in /experiments/ contains hardcoded
placeholder fitness values (erp_fitness = 0.89 + random.uniform(-0.03, 0.03)).
These MUST be replaced with actual computed values before final submission.
Run the actual token replay conformance check from the toolkit on the test logs
to obtain real fitness numbers. The actual toolkit fitness (from token_replay.py)
on noise-free P2P data is ~0.76, which is the correct figure used in the paper.

## Checklist Before Submission

- [ ] Run all experiments with real (non-simulated) fitness values
- [ ] Generate figures at 300 DPI
- [ ] Verify all DOIs in references.bib resolve
- [ ] Confirm Zenodo DOI 10.5281/zenodo.17739837 is public
- [ ] Add conference proceedings reference once published
- [ ] Check svjour3.cls availability in TeX installation
- [ ] Generate PDF and check figure quality
- [ ] Run spell check on LaTeX source
- [ ] Confirm author ORCID is registered and public
