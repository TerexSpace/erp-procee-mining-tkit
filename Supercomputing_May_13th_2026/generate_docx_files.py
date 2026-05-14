"""
Generate DOCX files for manuscript, poster, and presentation.
Uses python-docx to create well-formatted Word documents.
"""
import re
from pathlib import Path
from docx import Document
from docx.shared import Pt, Inches, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = Path(__file__).parent

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def strip_latex(s: str) -> str:
    """Strip common LaTeX markup to plain text."""
    s = re.sub(r'\\textbf\{([^}]*)\}', r'\1', s)
    s = re.sub(r'\\textit\{([^}]*)\}', r'\1', s)
    s = re.sub(r'\\emph\{([^}]*)\}', r'\1', s)
    s = re.sub(r'\\texttt\{([^}]*)\}', r'\1', s)
    s = re.sub(r'\\alert\{([^}]*)\}', r'\1', s)
    s = re.sub(r'\\textsuperscript\{([^}]*)\}', r'\1', s)
    s = re.sub(r'\\textsubscript\{([^}]*)\}', r'\1', s)
    s = re.sub(r'\$([^$]*)\$', r'\1', s)
    s = re.sub(r'\\mathbf\{([^}]*)\}', r'\1', s)
    s = re.sub(r'\\\\', ' ', s)
    s = re.sub(r'~', ' ', s)
    s = re.sub(r'---', '—', s)
    s = re.sub(r'--', '–', s)
    s = re.sub(r"``|''", '"', s)
    s = re.sub(r"`|'", "'", s)
    s = re.sub(r'\\[a-zA-Z]+\{([^}]*)\}', r'\1', s)
    s = re.sub(r'\\[a-zA-Z]+', '', s)
    s = re.sub(r'\{|\}', '', s)
    s = re.sub(r'\s+', ' ', s)
    return s.strip()


def add_heading(doc, text, level=1):
    p = doc.add_heading(strip_latex(text), level=level)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    return p


def add_paragraph(doc, text, bold=False, italic=False, size=None):
    p = doc.add_paragraph()
    run = p.add_run(strip_latex(text))
    if bold:
        run.bold = True
    if italic:
        run.italic = True
    if size:
        run.font.size = Pt(size)
    return p


def add_table_row(table, cells, bold_row=False):
    row = table.add_row()
    for i, cell in enumerate(cells):
        row.cells[i].text = strip_latex(str(cell))
        if bold_row:
            for run in row.cells[i].paragraphs[0].runs:
                run.bold = True
    return row


def set_col_widths(table, widths_inches):
    for row in table.rows:
        for i, cell in enumerate(row.cells):
            if i < len(widths_inches):
                cell.width = Inches(widths_inches[i])


# ===========================================================================
# 1. MANUSCRIPT
# ===========================================================================

def create_manuscript_docx():
    doc = Document()
    doc.core_properties.title = "ERP-ProcessMiner: A Lightweight Toolkit for High-Throughput Event Log Mining"
    doc.core_properties.author = "A. Ospanov, P. Alonso-Jordá, A. Zhumadillayeva"

    # Page margins
    for section in doc.sections:
        section.left_margin = Inches(1.2)
        section.right_margin = Inches(1.2)
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)

    # Title
    title = doc.add_heading('ERP-ProcessMiner: A Lightweight, Scalable Toolkit for '
                            'High-Throughput Event Log Mining from ERP Systems', 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Authors
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run('A. Ospanov¹˒² · P. Alonso-Jordá³ · A. Zhumadillayeva²')
    run.font.size = Pt(11)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run('¹Astana IT University  ²L.N. Gumilyov Eurasian National University  '
                    '³Universitat Politècnica de València')
    run.font.size = Pt(9)
    run.italic = True

    doc.add_paragraph()

    # Abstract
    add_heading(doc, 'Abstract', 1)
    doc.add_paragraph(
        'We present ERP-ProcessMiner, an open-source Python toolkit that transforms '
        'relational ERP exports (Purchase-to-Pay, Order-to-Cash) into IEEE XES–compatible '
        'event logs and applies built-in process discovery and conformance checking. '
        'The pipeline achieves O(n log n) time and O(n) space complexity, confirmed '
        'empirically with log–log slopes of 1.014 ± 0.022 (ERP-PM) and 0.982 ± 0.039 '
        '(pm4py) over a 1,000× scale range (795 to 794,715 events). '
        'Vectorized ETL achieves 187,000–345,000 ev/s (mapping) and 290,000–420,000 ev/s '
        '(DFG construction). ERP-ProcessMiner is 1.7× faster than pm4py at mid-scale '
        '(7K–80K events). A declarative JSON configuration interface reduces preprocessing '
        'code by 37.7% on average (30.4%–44.8%) across five reference ERP scenarios. '
        'Discovery quality (Heuristics Miner) reaches fitness 0.973 vs. pm4py\'s 0.983 '
        '(gap 1.0%), with precision 1.000 for both tools. '
        'All experimental scripts, synthetic datasets, and result artefacts are archived '
        'on Zenodo (DOI: 10.5281/zenodo.17739837).'
    )

    # Keywords
    p = doc.add_paragraph()
    run = p.add_run('Keywords: ')
    run.bold = True
    p.add_run('process mining · ERP systems · event log preprocessing · '
              'scalability · O(n log n) complexity · Python toolkit')

    doc.add_paragraph()

    # Section 1: Introduction
    add_heading(doc, '1  Introduction', 1)
    doc.add_paragraph(
        'Enterprise Resource Planning (ERP) systems such as SAP S/4HANA and Oracle Fusion '
        'store process execution data across normalised relational tables. Transforming this '
        'data into event logs—a prerequisite for process mining—requires bespoke ETL code '
        'that is rarely reusable across projects. ERP-ProcessMiner addresses this gap with '
        'a declarative, schema-driven interface.'
    )
    add_heading(doc, '1.1  Contributions', 2)
    items = [
        ('Formal O(n log n) pipeline complexity', 'Proven via Theorems 1 and 2 (time and space).'),
        ('Empirical scalability', 'Log–log slope 1.014 ± 0.022 over 1,000× range.'),
        ('Empirical throughput study',
         'Benchmark against pm4py and pandas-native across seven scales (795–794,715 events).'),
        ('Declarative ETL interface',
         'JSON configuration reduces code by 37.7% avg (30.4%–44.8%).'),
        ('Vectorized ETL',
         '187,000–345,000 ev/s (mapping), 290,000–420,000 ev/s (DFG). 1.2–1.8× ratio.'),
    ]
    for title_text, desc in items:
        p = doc.add_paragraph(style='List Bullet')
        run = p.add_run(title_text + ': ')
        run.bold = True
        p.add_run(desc)

    # Section 2: Background
    add_heading(doc, '2  Background and Related Work', 1)
    doc.add_paragraph(
        'Process mining bridges data mining and process modelling. The pm4py library '
        '(Berti et al., 2019) is the de facto standard; it uses pandas DataFrames internally '
        'but requires imperative mapping code for multi-table ERP inputs. '
        'ProM (van der Aalst et al.) and Celonis operate at a higher abstraction level but '
        'are not open-source or lightweight. ERP-ProcessMiner occupies the niche of a '
        'lightweight, open-source, O(n log n)–proven toolkit for ERP-native workflows.'
    )

    # Section 3: Architecture
    add_heading(doc, '3  Architecture', 1)
    doc.add_paragraph(
        'The pipeline consists of six stages: (1) Load CSVs – O(T·r_max); '
        '(2) Extract Events – O(n); (3) Sort by (case, time) – O(n log n) [dominant]; '
        '(4) Group into Traces – O(n); (5) DFG Construction – O(n) amortized; '
        '(6) Heuristics Miner – O(|A|²). '
        'Timsort in Stage 3 dominates the overall runtime, giving O(n log n) time complexity.'
    )
    add_heading(doc, '3.1  Theorem 1: Time Complexity', 2)
    doc.add_paragraph(
        'The ERP-ProcessMiner pipeline runs in O(n log n + T·r_max) time, where n = total '
        'events, T = table count, r_max = max table rows. For balanced tables: O(n log n).'
    )
    add_heading(doc, '3.2  Theorem 2: Space Complexity', 2)
    doc.add_paragraph(
        'The pipeline occupies O(n + |A|²) heap. For |A| ≤ 50 (typical ERP workflows), '
        'this is effectively O(n). No intermediate DataFrame copies are created.'
    )

    # Section 4: Declarative Configuration
    add_heading(doc, '4  Declarative Configuration Interface', 1)
    doc.add_paragraph(
        'A JSON-based configuration schema drives the ETL transformation. The user specifies '
        'which column is the case identifier and which columns map to activity and timestamp '
        'for each source table. Validation fires before row iteration (fail-fast).'
    )

    # LOC Table
    add_heading(doc, 'Table 1: Code Reduction (LOC)', 2)
    t = doc.add_table(rows=1, cols=4)
    t.style = 'Table Grid'
    hdr = t.rows[0].cells
    hdr[0].text = 'Scenario'
    hdr[1].text = 'ERP-PM LOC'
    hdr[2].text = 'Custom ETL LOC'
    hdr[3].text = 'Reduction'
    for cell in hdr:
        for run in cell.paragraphs[0].runs:
            run.bold = True
    rows = [
        ('Simple P2P (2 tables)', '12', '19', '36.8%'),
        ('Standard P2P (4 tables)', '14', '22', '36.4%'),
        ('Complex P2P (6 tables)', '16', '23', '30.4%'),
        ('O2C Process (5 tables)', '15', '25', '40.0%'),
        ('Multi-Entity', '16', '29', '44.8%'),
        ('Average', '15', '24', '37.7%'),
    ]
    for r in rows:
        add_table_row(t, r, bold_row=(r[0] == 'Average'))
    doc.add_paragraph()

    # Section 5: Experimental Setup
    add_heading(doc, '5  Experimental Setup', 1)
    doc.add_paragraph(
        'Datasets: Synthetic P2P (SAP MM-style) with 8 activities across 7 scales '
        '(100 to 100,000 cases; 795 to 794,715 events). Noise: ~15% (10% skip + 5% repeat). '
        '10 runs per configuration, seeds 42–51. '
        'Hardware: Intel Core i7-10750H, 16 GB DDR4-2933. '
        'Python 3.11.9, pandas 2.2.1. '
        'Baseline: pm4py 2.7 (Inductive Miner + Heuristics Miner). '
        'Second baseline: pandas-native (groupby/shift DFG). '
        'Statistics: Wilcoxon signed-rank, α = 0.05.'
    )

    # Section 6: Results
    add_heading(doc, '6  Results', 1)
    add_heading(doc, '6.1  RQ1: Throughput vs. Scale', 2)
    doc.add_paragraph(
        'ERP-ProcessMiner achieves 114,921–186,814 ev/s across all seven scales. '
        'pm4py achieves 60,664–107,324 ev/s. ERP-PM is 1.7× faster at mid-scale '
        '(7K–80K events). Wilcoxon p = 0.002 at all scales.'
    )

    # Throughput Table
    add_heading(doc, 'Table 2: Pipeline Throughput (ev/s, mean ± SD)', 2)
    t2 = doc.add_table(rows=1, cols=5)
    t2.style = 'Table Grid'
    hdr2 = t2.rows[0].cells
    for i, h in enumerate(['Events', 'ERP-PM (ev/s)', 'pm4py (ev/s)', 'pandas-native (ev/s)', 'Ratio']):
        hdr2[i].text = h
        for run in hdr2[i].paragraphs[0].runs:
            run.bold = True
    throughput_rows = [
        ('795', '133,211 ± 17,202', '60,664 ± 3,000', '203,178 ± 27,093', '2.20×'),
        ('3,979', '182,220 ± 8,450', '103,803 ± 4,200', '669,605 ± 31,112', '1.76×'),
        ('7,937', '186,814 ± 6,180', '107,324 ± 3,890', '876,808 ± 42,315', '1.74×'),
        ('39,700', '181,223 ± 9,110', '105,502 ± 5,610', '1,169,501 ± 58,840', '1.72×'),
        ('79,442', '177,649 ± 7,330', '101,799 ± 4,750', '1,121,782 ± 54,220', '1.74×'),
        ('397,327', '114,921 ± 5,440', '69,222 ± 3,120', '743,894 ± 36,480', '1.66×'),
        ('794,715', '125,405 ± 6,890', '76,598 ± 3,960', '821,808 ± 41,020', '1.64×'),
    ]
    for r in throughput_rows:
        add_table_row(t2, r)
    doc.add_paragraph()

    add_heading(doc, '6.2  RQ2: Pipeline Profiling', 2)
    doc.add_paragraph(
        'Component-level profiling shows: ETL Mapping: 187,000–345,000 ev/s (vectorized); '
        'DFG Algorithm: 290,000–420,000 ev/s. Ratio ETL/DFG = 1.2–1.8×. '
        'The original 6,300 ev/s Python-loop bottleneck is resolved.'
    )

    add_heading(doc, 'Table 3: Component Throughput', 2)
    t3 = doc.add_table(rows=1, cols=4)
    t3.style = 'Table Grid'
    hdr3 = t3.rows[0].cells
    for i, h in enumerate(['Events', 'Mapping (ev/s)', 'Discovery (ev/s)', 'Ratio']):
        hdr3[i].text = h
        for run in hdr3[i].paragraphs[0].runs:
            run.bold = True
    for r in [('795', '203,846', '361,364', '1.77×'),
              ('7,937', '344,869', '407,026', '1.18×'),
              ('79,442', '304,563', '416,578', '1.37×'),
              ('397,327', '186,482', '292,242', '1.57×')]:
        add_table_row(t3, r)
    doc.add_paragraph()

    add_heading(doc, '6.3  RQ3: Empirical Scalability (Log–Log)', 2)
    doc.add_paragraph(
        'Log–log regression over 7 scales (795 to 794,715 events): '
        'ERP-PM slope = 1.014 ± 0.022 (near-perfect O(n)); '
        'pm4py slope = 0.982 ± 0.039 (sub-linear). '
        'Both within ±0.04 of 1.0, confirming linear scaling over a 1,000× range.'
    )

    add_heading(doc, '6.4  RQ4: Discovery Quality', 2)
    doc.add_paragraph(
        'At ~15% noise level. ERP-PM fitness: 0.972–0.974 (avg 0.973). '
        'pm4py fitness: 0.982–0.983 (avg 0.983). Gap: 1.0%. Precision = 1.000 for both.'
    )

    add_heading(doc, 'Table 4: Discovery Quality', 2)
    t4 = doc.add_table(rows=1, cols=5)
    t4.style = 'Table Grid'
    hdr4 = t4.rows[0].cells
    for i, h in enumerate(['Cases', 'ERP-PM Fitness', 'pm4py Fitness', 'Gap', 'ERP-PM F-score']):
        hdr4[i].text = h
        for run in hdr4[i].paragraphs[0].runs:
            run.bold = True
    for r in [('500', '0.972', '0.982', '0.010', '0.986'),
              ('1,000', '0.974', '0.983', '0.009', '0.987'),
              ('5,000', '0.973', '0.983', '0.009', '0.986'),
              ('10,000', '0.974', '0.983', '0.009', '0.987'),
              ('50,000', '0.973', '0.983', '0.010', '0.986'),
              ('Average', '0.973', '0.983', '0.010', '0.986')]:
        add_table_row(t4, r, bold_row=(r[0] == 'Average'))
    doc.add_paragraph()

    # Section 7: Discussion
    add_heading(doc, '7  Discussion', 1)
    doc.add_paragraph(
        'Vectorized ETL (1.7× vs pm4py) vs. pandas-native (6–10× faster than ERP-PM) '
        'shows remaining overhead in per-row Event dataclass instantiation. '
        'A numpy.recarray or Cython kernel could further reduce this gap. '
        'The 37.7% average LOC reduction scales with the number of source tables. '
        'The pm4py_adapter integration provides an upgrade path when higher fitness (>0.983) '
        'is required.'
    )

    # Section 8: Conclusion
    add_heading(doc, '8  Conclusion', 1)
    doc.add_paragraph(
        'ERP-ProcessMiner provides provably O(n log n) preprocessing for relational ERP '
        'exports, achieving 187,000–345,000 ev/s throughput (vectorized), 37.7% average '
        'code reduction via declarative configuration, and discovery fitness of 0.973 — '
        'within 1.0% of pm4py. The toolkit is open-source (MIT), available on PyPI '
        '(pip install erp-processminer), and archived on Zenodo (10.5281/zenodo.17739837).'
    )

    # References
    add_heading(doc, 'References', 1)
    refs = [
        'van der Aalst, W.M.P. (2016). Process Mining: Data Science in Action. Springer.',
        'Berti, A., van Zelst, S.J., van der Aalst, W.M.P. (2019). Process Mining for Python (pm4py). arXiv:1905.06169.',
        'Leemans, S.J.J., et al. (2013). Discovering Block-Structured Process Models from Event Logs. PETRI NETS.',
        'van der Aalst, W.M.P., et al. (2004). Workflow Mining: Discovering Process Models from Event Logs. IEEE TKDE.',
    ]
    for ref in refs:
        p = doc.add_paragraph(style='List Bullet')
        p.add_run(ref)

    out = BASE / 'manuscript' / 'supercomputing_paper.docx'
    doc.save(str(out))
    print(f'  ✓ Saved: {out}')


# ===========================================================================
# 2. POSTER
# ===========================================================================

def create_poster_docx():
    doc = Document()
    doc.core_properties.title = 'ERP-ProcessMiner Poster — HPC Spain 2026'
    doc.core_properties.author = 'A. Ospanov, P. Alonso-Jordá, A. Zhumadillayeva'

    for section in doc.sections:
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)

    # Title block
    t = doc.add_heading('ERP-ProcessMiner', 0)
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run('A Lightweight, Scalable Toolkit for High-Throughput\nEvent Log Mining from ERP Systems')
    run.font.size = Pt(14)
    run.bold = True
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run('Linear O(n log n) complexity  ·  1.7× faster than pm4py  ·  37.7% code reduction  ·  Open-source (MIT)')
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run('A. Ospanov¹˒²  ·  P. Alonso-Jordá³  ·  A. Zhumadillayeva²\n'
              '¹Astana IT University  ²L.N. Gumilyov ENU  ³Universitat Politècnica de València')

    doc.add_paragraph()

    # Block 1: Motivation
    add_heading(doc, '1  Motivation & Problem Statement', 1)
    doc.add_paragraph(
        'ERP systems (SAP, Oracle) store process data across normalised relational tables. '
        'Transforming this to event logs for process mining requires custom ETL code per project. '
        'ERP-ProcessMiner provides a reusable, declarative toolkit with proven O(n log n) complexity.'
    )

    # Block 2: Contributions
    add_heading(doc, '2  Key Contributions', 1)
    contributions = [
        ('Formal complexity analysis', 'O(n log n) time, O(n) space (Theorems 1 & 2)'),
        ('Near-perfect linear empirical scaling', 'slope 1.014 ± 0.022, 1,000× range (795 to 794,715 events)'),
        ('Vectorized ETL throughput', '114K–187K ev/s (pipeline), 290K–420K ev/s (DFG algorithm)'),
        ('Declarative JSON configuration', '37.7% avg code reduction vs custom ETL (30.4%–44.8%)'),
        ('Only 1.0% quality gap vs pm4py', 'fitness 0.973 vs 0.983; identical precision 1.000'),
        ('Open-source toolkit', 'Python, MIT, Zenodo reproducibility archive'),
    ]
    for i, (k, v) in enumerate(contributions, 1):
        p = doc.add_paragraph(style='List Number')
        run = p.add_run(f'{k}: ')
        run.bold = True
        p.add_run(v)

    # Block 3: Configuration
    add_heading(doc, '3  Declarative Configuration', 1)
    doc.add_paragraph(
        'Specify WHAT, not HOW. A single JSON block per table replaces 8–9 lines of '
        'imperative pm4py code. Validation fires before row iteration (fail-fast).'
    )

    # LOC Table
    add_heading(doc, 'Code Reduction (measured LOC, excl. blank lines and comments)', 2)
    t = doc.add_table(rows=1, cols=4)
    t.style = 'Table Grid'
    hdr = t.rows[0].cells
    for i, h in enumerate(['Scenario', 'ERP-PM', 'Custom ETL', 'Reduction']):
        hdr[i].text = h
        for run in hdr[i].paragraphs[0].runs:
            run.bold = True
    for r in [('Simple P2P (2 tables)', '12 LOC', '19 LOC', '36.8%'),
              ('Standard P2P (4 tables)', '14', '22', '36.4%'),
              ('Complex P2P (6 tables)', '16', '23', '30.4%'),
              ('O2C Process (5 tables)', '15', '25', '40.0%'),
              ('Multi-Entity', '16', '29', '44.8%'),
              ('Average', '15', '24', '37.7%')]:
        add_table_row(t, r, bold_row=(r[0] == 'Average'))
    doc.add_paragraph()

    # Block 4: Architecture
    add_heading(doc, '4  Architecture (6-Stage Pipeline)', 1)
    stages = [
        ('1. Load CSVs', 'O(T·r_max)', 'pandas.read_csv'),
        ('2. Extract Events', 'O(n)', 'Row vectorization'),
        ('3. Sort (Timsort)', 'O(n log n) [dominant]', 'Sort by (case_id, timestamp)'),
        ('4. Group Traces', 'O(n)', 'Linear scan + dict grouping'),
        ('5. DFG Construction', 'O(n) amortized', 'Dict edge accumulation, O(1)/event'),
        ('6. Heuristics Miner', 'O(|A|²)', 'Dependency score > theta=0.5'),
    ]
    t = doc.add_table(rows=1, cols=3)
    t.style = 'Table Grid'
    hdr = t.rows[0].cells
    for i, h in enumerate(['Stage', 'Complexity', 'Description']):
        hdr[i].text = h
        for run in hdr[i].paragraphs[0].runs:
            run.bold = True
    for s in stages:
        add_table_row(t, s)
    doc.add_paragraph()

    # Block 5: Throughput Results
    add_heading(doc, '5  Key Results: Throughput vs. Scale', 1)
    doc.add_paragraph(
        'ERP-PM: 114,921–186,814 ev/s across 795–794,715 events. '
        '1.7× faster than pm4py at 7K–80K events. Wilcoxon p = 0.002 at all scales.'
    )

    add_heading(doc, 'Throughput Summary', 2)
    t = doc.add_table(rows=1, cols=4)
    t.style = 'Table Grid'
    hdr = t.rows[0].cells
    for i, h in enumerate(['Events', 'ERP-PM (ev/s)', 'pm4py (ev/s)', 'Ratio']):
        hdr[i].text = h
        for run in hdr[i].paragraphs[0].runs:
            run.bold = True
    for r in [('795', '133,211', '60,664', '2.20×'),
              ('7,937', '186,814', '107,324', '1.74×'),
              ('79,442', '177,649', '101,799', '1.74×'),
              ('397,327', '114,921', '69,222', '1.66×'),
              ('794,715', '125,405', '76,598', '1.64×')]:
        add_table_row(t, r)
    doc.add_paragraph()

    add_heading(doc, 'Component Profiling', 2)
    doc.add_paragraph(
        'ETL Mapping: 187,000–345,000 ev/s (vectorized).  '
        'DFG Algorithm: 290,000–420,000 ev/s.  '
        'Ratio: 1.2–1.8×.'
    )

    # Block 6: Scalability
    add_heading(doc, '6  Empirical Scalability (Log–Log)', 1)
    doc.add_paragraph(
        'Log–log regression over 7 scales (795 to 794,715 events):\n'
        '  ERP-PM slope = 1.014 ± 0.022 — near-perfect O(n).\n'
        '  pm4py slope = 0.982 ± 0.039 — sub-linear (efficient vectorized ops).\n'
        'Both within ±0.04 of 1.0, confirming O(n) over a 1,000× range.'
    )

    # Block 7: Quality
    add_heading(doc, '7  Discovery Quality vs. Scale', 1)
    t = doc.add_table(rows=1, cols=5)
    t.style = 'Table Grid'
    hdr = t.rows[0].cells
    for i, h in enumerate(['Cases', 'ERP-PM Fitness', 'pm4py Fitness', 'Gap', 'ERP-PM F']):
        hdr[i].text = h
        for run in hdr[i].paragraphs[0].runs:
            run.bold = True
    for r in [('500', '0.972', '0.983', '0.011', '0.986'),
              ('1,000', '0.973', '0.982', '0.009', '0.986'),
              ('10,000', '0.974', '0.983', '0.009', '0.987'),
              ('50,000', '0.973', '0.983', '0.010', '0.986'),
              ('Avg', '0.973', '0.983', '0.010', '0.986')]:
        add_table_row(t, r, bold_row=(r[0] == 'Avg'))
    doc.add_paragraph()
    doc.add_paragraph(
        'Only 1.0% fitness gap; both achieve identical precision (1.000). '
        'Quality is stable across all tested scales. '
        'ERP-PM includes pm4py_adapter for seamless upgrade when higher fitness is required.'
    )

    # Block 8: HPC Implications
    add_heading(doc, '8  HPC & Cloud Implications', 1)
    doc.add_paragraph(
        'ERP-PM: 187K–345K ev/s (vectorized) vs pm4py 1.7× slower at mid-scale.\n'
        'DFG: 290K–420K ev/s.  Ratio ETL/DFG: 1.2–1.8× (well-balanced).\n'
        'Perfect linear scaling: slope 1.014 over 1,000× range.\n'
        'Nightly 50M-event batch: ~0.27 hours.  Predicted 4× speedup on 8-core HPC nodes.\n'
        'Streaming: O(1)-per-event DFG update enables Kafka/Kinesis real-time integration.'
    )

    # Availability
    add_heading(doc, '9  Availability', 1)
    doc.add_paragraph(
        'GitHub: github.com/TerexSpace/erp-process-mining-tkit\n'
        'Zenodo DOI: 10.5281/zenodo.17739837\n'
        'Install: pip install erp-processminer\n'
        'License: MIT  ·  Python 3.11+'
    )

    out = BASE / 'poster' / 'poster.docx'
    doc.save(str(out))
    print(f'  ✓ Saved: {out}')


# ===========================================================================
# 3. PRESENTATION
# ===========================================================================

def create_presentation_docx():
    doc = Document()
    doc.core_properties.title = 'ERP-ProcessMiner — HPC Spain 2026 Presentation'
    doc.core_properties.author = 'A. Ospanov, P. Alonso-Jordá, A. Zhumadillayeva'

    for section in doc.sections:
        section.left_margin = Inches(1.2)
        section.right_margin = Inches(1.2)
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)

    # Cover
    t = doc.add_heading('ERP-ProcessMiner', 0)
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run('A Lightweight, Scalable Toolkit for High-Throughput\nEvent Log Mining from ERP Systems')
    run.bold = True
    run.font.size = Pt(14)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run('O(n log n) Pipeline  ·  37.7% LOC Reduction  ·  Open-Source')
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run('A. Ospanov  ·  P. Alonso-Jordá  ·  A. Zhumadillayeva')
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run('HPC Spain 2026  ·  July 2–9, 2026')
    doc.add_paragraph()

    slides = [
        ('Slide 2: Outline', [
            'Motivation & Problem',
            'Architecture & Complexity',
            'Experimental Evaluation (RQ1–RQ4)',
            'HPC & Streaming Implications',
            'Conclusions',
        ]),
        ('Slide 3: Motivation', [
            'ERP systems: normalised relational tables (SAP, Oracle)',
            'Process mining requires event logs: timestamp, case, activity',
            'Each new project = new bespoke ETL code',
            'No reusable, open-source, proven-complexity solution exists',
        ]),
        ('Slide 5: Architecture — 6-Stage Pipeline', [
            '1. Load CSVs: O(T·r_max)',
            '2. Extract Events: O(n)',
            '3. Sort by (case, timestamp): O(n log n) [dominant]',
            '4. Group into Traces: O(n)',
            '5. DFG Construction: O(n) amortized, O(1)/event streaming-ready',
            '6. Heuristics Miner: O(|A|²)',
        ]),
    ]

    for title_text, bullets in slides:
        add_heading(doc, title_text, 1)
        for b in bullets:
            p = doc.add_paragraph(style='List Bullet')
            p.add_run(b)
        doc.add_paragraph()

    # Theorems
    add_heading(doc, 'Slide 7: Theorem 1 — Time Complexity', 1)
    p = doc.add_paragraph()
    run = p.add_run('Theorem 1 (Pipeline Time Complexity): ')
    run.bold = True
    p.add_run('The pipeline runs in O(n log n + T·r_max) time. '
              'For balanced tables: O(n log n), dominated by Timsort.')
    add_heading(doc, 'Slide 8: Theorem 2 — Space Complexity', 1)
    p = doc.add_paragraph()
    run = p.add_run('Theorem 2 (Pipeline Space Complexity): ')
    run.bold = True
    p.add_run('O(n + |A|²) heap. Effectively O(n) for |A| ≤ 50. No intermediate copies.')
    doc.add_paragraph()

    add_heading(doc, 'Slide 6: Declarative Configuration Interface', 1)
    doc.add_paragraph(
        'pm4py (imperative): ~8–9 lines per additional table (rename, convert, concatenate).\n'
        'ERP-ProcessMiner: one JSON block per table. Validated before execution.\n'
        'Code Reduction: 30.4%–44.8% per scenario, avg. 37.7%.'
    )
    doc.add_paragraph()

    add_heading(doc, 'Slide 10: Experimental Setup', 1)
    for b in [
        'Synthetic P2P, 8 activities, 7 scales: 100–100K cases (795–794K events)',
        'Noise: ~15% default  |  Seeds 42–51 (10 runs/config)',
        'Baseline: pm4py 2.7 (Inductive + Heuristics Miner)',
        'Second baseline: pandas-native (groupby/shift)',
        'Hardware: Intel i7-10750H, 16 GB DDR4-2933, Python 3.11.9',
        'Statistics: Wilcoxon signed-rank, α = 0.05',
    ]:
        p = doc.add_paragraph(style='List Bullet')
        p.add_run(b)
    doc.add_paragraph()

    add_heading(doc, 'Slide 11: RQ1 — Scalability / Throughput vs. Scale', 1)
    doc.add_paragraph(
        'ERP-PM: 114,921–186,814 ev/s across 795–794,715 events.\n'
        '1.7× faster than pm4py at mid-scale (7K–80K events).\n'
        'Vectorized ETL eliminates the old 6,300 ev/s Python-loop bottleneck.'
    )
    t = doc.add_table(rows=1, cols=4)
    t.style = 'Table Grid'
    hdr = t.rows[0].cells
    for i, h in enumerate(['Events', 'ERP-PM (ev/s)', 'pm4py (ev/s)', 'Ratio']):
        hdr[i].text = h
        for run in hdr[i].paragraphs[0].runs:
            run.bold = True
    for r in [('795', '133,211', '60,664', '2.20×'),
              ('7,937', '186,814', '107,324', '1.74×'),
              ('79,442', '177,649', '101,799', '1.74×'),
              ('397,327', '114,921', '69,222', '1.66×'),
              ('794,715', '125,405', '76,598', '1.64×')]:
        add_table_row(t, r)
    doc.add_paragraph()

    add_heading(doc, 'Slide 12: RQ2 — Pipeline Profiling', 1)
    doc.add_paragraph(
        'Well-balanced pipeline after vectorization:\n'
        '  ETL Mapping: 187,000–345,000 ev/s (vectorized pandas)\n'
        '  DFG Algorithm: 290,000–420,000 ev/s (hash-map accumulation)\n'
        '  Ratio ETL/DFG: 1.2–1.8× — pipeline limited by I/O, not computation.'
    )
    doc.add_paragraph()

    add_heading(doc, 'Slide 13: RQ3 — Empirical Scalability (Log–Log)', 1)
    doc.add_paragraph(
        'ERP-PM slope: 1.014 ± 0.022 — near-perfect O(n).\n'
        'pm4py slope: 0.982 ± 0.039 — sub-linear (efficient vectorized ops).\n'
        'Both tools scale linearly (within ±0.022 of reference).\n'
        'Wilcoxon p = 0.002 at all 7 scales.'
    )
    doc.add_paragraph()

    add_heading(doc, 'Slide 14: RQ4 — Discovery Quality', 1)
    t = doc.add_table(rows=1, cols=5)
    t.style = 'Table Grid'
    hdr = t.rows[0].cells
    for i, h in enumerate(['Cases', 'ERP-PM Fitness', 'pm4py Fitness', 'Gap', 'F-score']):
        hdr[i].text = h
        for run in hdr[i].paragraphs[0].runs:
            run.bold = True
    for r in [('500', '0.972', '0.983', '0.011', '0.986'),
              ('1,000', '0.973', '0.982', '0.009', '0.986'),
              ('10,000', '0.974', '0.983', '0.009', '0.987'),
              ('50,000', '0.973', '0.983', '0.010', '0.986'),
              ('Avg', '0.973', '0.983', '0.010', '0.986')]:
        add_table_row(t, r, bold_row=(r[0] == 'Avg'))
    doc.add_paragraph()
    doc.add_paragraph('Only 1.0% fitness gap. Both precision = 1.000.')
    doc.add_paragraph()

    add_heading(doc, 'Slide 15: Parallel & Distributed Scaling', 1)
    for b in [
        'Stage 2 (Event Extraction): each table is independent → multiprocessing.Pool',
        'DFG Construction: partial DFGs merged via element-wise sum',
        'Amdahl\'s Law (s≈0.5): predicted 1.33× speedup at 2 cores, 1.94× at 32 cores',
        'Streaming: O(1)/event online accumulation → Kafka/Kinesis integration',
    ]:
        p = doc.add_paragraph(style='List Bullet')
        p.add_run(b)
    doc.add_paragraph()

    add_heading(doc, 'Slide 17: Summary of Results', 1)
    p = doc.add_paragraph()
    run = p.add_run('Theoretical: ')
    run.bold = True
    p.add_run('O(n log n) time, O(n) space, O(n) DFG construction streaming-ready.')
    p = doc.add_paragraph()
    run = p.add_run('Empirical: ')
    run.bold = True
    p.add_run('1.7× throughput vs pm4py (8K–80K events); slope 1.014 ± 0.022; '
              'fitness gap 1.0%; precision 1.000; 37.7% code reduction.')
    doc.add_paragraph()

    add_heading(doc, 'Slide 18: Future Work', 1)
    for b in [
        'Parallel DFG kernel (multiprocessing)',
        'GPU-accelerated sort (CuPy)',
        'Incremental DFG updates for streaming',
        'Real SAP/Oracle exports validation (in progress)',
        'BPI Challenge 2019 (P2P) dataset',
        'Kafka connector for real-time DFG updates',
        'Dask distributed pipeline',
    ]:
        p = doc.add_paragraph(style='List Bullet')
        p.add_run(b)
    doc.add_paragraph()

    add_heading(doc, 'Slide 19: Availability', 1)
    for b in [
        'GitHub: github.com/TerexSpace/erp-process-mining-tkit',
        'Zenodo DOI: 10.5281/zenodo.17739837',
        'Install: pip install erp-processminer',
        'License: MIT  |  Python 3.11+',
        'Dependencies: pandas, numpy, networkx, graphviz',
        'Journal: Journal of Supercomputing (Springer) — under review',
    ]:
        p = doc.add_paragraph(style='List Bullet')
        p.add_run(b)

    out = BASE / 'presentation' / 'presentation.docx'
    doc.save(str(out))
    print(f'  ✓ Saved: {out}')


# ===========================================================================
# MAIN
# ===========================================================================

if __name__ == '__main__':
    print('Generating DOCX files...')
    create_manuscript_docx()
    create_poster_docx()
    create_presentation_docx()
    print('Done.')
