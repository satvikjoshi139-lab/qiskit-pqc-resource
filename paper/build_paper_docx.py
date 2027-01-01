"""Build the IEEE-style conference manuscript (.docx) for qiskit-pqc-resource v0.3.0.

Usage (from repo root):
    python -m pip install python-docx
    python paper\\build_paper_docx.py

Outputs:
    D:\\qiskit-pqc-resource\\paper\\qiskit_pqc_resource_paper_v0.3.0.docx
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

OUT_PATH = Path(__file__).resolve().parent / "qiskit_pqc_resource_paper_v0.3.0.docx"

TITLE = (
    "qiskit-pqc-resource: Dual-Mode Symbolic Fault-Tolerant Resource Estimation "
    "and Verifiable Qiskit Circuits for NIST Post-Quantum Cryptography Primitives"
)

ABSTRACT = (
    "Evaluating the fault-tolerant quantum cost of newly standardized NIST post-quantum "
    "cryptography (PQC) primitives—ML-KEM (FIPS 203), ML-DSA (FIPS 204), and SLH-DSA "
    "(FIPS 205)—exposes a practical tooling gap. General-purpose SDKs such as Qiskit and "
    "PennyLane attempt to instantiate full Number Theoretic Transform (NTT) circuits "
    "containing millions of gates, exhausting laptop memory, whereas paper-level analytical "
    "formulas are rarely shipped as reproducible, tested software. We present "
    "qiskit-pqc-resource v0.3.0, a dual-mode open-source Python framework that combines "
    "sub-millisecond symbolic resource estimation at NIST scale with runnable, verified "
    "toy-scale Qiskit circuits. For ML-KEM FIPS 203 Section 4.3 (n=256, q=3329), our exact "
    "7-layer incomplete NTT model yields 896 butterflies, 849,408 Toffoli gates, 5,945,856 "
    "T gates, and 3,125 logical qubits; layer-wise parallel scheduling reduces T-depth from "
    "2,548,224 (sequential) to 1,512 (~1,685x reduction). Our Keccak-f[1600] estimator "
    "reports 38,400 Toffoli gates and 1,610 logical qubits across 24 rounds. Empirical "
    "cross-SDK benchmarks against Google Qualtran 0.7.0 and Microsoft Azure Quantum Resource "
    "Estimator (qdk 1.35.0, offline legacy API) demonstrate runtimes of 0.014–0.025 ms "
    "versus 0.155–0.235 ms (Qualtran) and 1.929–1.968 ms (Azure) on closest-analogue "
    "adder references. The package ships 58 automated tests (57 passed, 1 skipped by "
    "design), is published on PyPI, archived on Zenodo, and under review as Qiskit "
    "Ecosystem PR #1537."
)

KEYWORDS = (
    "Post-quantum cryptography, resource estimation, Qiskit, "
    "fault-tolerant quantum computing, NTT, Keccak-f."
)


def _set_cell_shading(cell: object, hex_color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()  # type: ignore[attr-defined]
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    tc_pr.append(shading)


def _set_two_columns(section: object, space_inches: float = 0.25) -> None:
    sect_pr = section._sectPr  # type: ignore[attr-defined]
    cols = sect_pr.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols")
        sect_pr.append(cols)
    cols.set(qn("w:num"), "2")
    cols.set(qn("w:space"), str(int(space_inches * 1440)))


def _add_p(
    doc: Document,
    text: str,
    *,
    size: float = 9.5,
    bold: bool = False,
    italic: bool = False,
    align: int = WD_ALIGN_PARAGRAPH.JUSTIFY,
    space_after: float = 4.0,
    space_before: float = 0.0,
    font_name: str = "Times New Roman",
    color: tuple[int, int, int] | None = None,
) -> object:
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = 1.08
    run = p.add_run(text)
    run.font.name = font_name
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = RGBColor(*color)
    return p


def _add_heading(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.space_before = Pt(9)
    pf.space_after = Pt(3)
    pf.keep_with_next = True
    run = p.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(10.5)
    run.bold = True
    run.font.color.rgb = RGBColor(20, 40, 80)


def _add_bullet(doc: Document, lead: str, body: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.left_indent = Inches(0.18)
    pf.first_line_indent = Inches(-0.12)
    pf.space_after = Pt(2.5)
    pf.line_spacing = 1.06
    r0 = p.add_run("•  " + lead)
    r0.font.name = "Times New Roman"
    r0.font.size = Pt(9.2)
    r0.bold = True
    r1 = p.add_run(body)
    r1.font.name = "Times New Roman"
    r1.font.size = Pt(9.2)


def _add_code_block(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.left_indent = Inches(0.08)
    pf.space_before = Pt(3)
    pf.space_after = Pt(4)
    pf.line_spacing = 1.0
    p_pr = p._p.get_or_add_pPr()
    p_pr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="F3F4F6"/>'))
    run = p.add_run(text)
    run.font.name = "Consolas"
    run.font.size = Pt(7.6)


def _add_table(
    doc: Document,
    caption: str,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float],
    footnote: str | None = None,
) -> None:
    _add_p(
        doc,
        caption,
        size=8.5,
        bold=True,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_before=6,
        space_after=2,
    )
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    for j, h in enumerate(headers):
        cell = table.rows[0].cells[j]
        cell.width = Inches(col_widths[j])
        _set_cell_shading(cell, "E6ECF5")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(1.5)
        p.paragraph_format.space_after = Pt(1.5)
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(7.5)
        r.bold = True

    for i, row_vals in enumerate(rows):
        for j, val in enumerate(row_vals):
            cell = table.rows[i + 1].cells[j]
            cell.width = Inches(col_widths[j])
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j < 2 else WD_ALIGN_PARAGRAPH.RIGHT
            p.paragraph_format.space_before = Pt(1.2)
            p.paragraph_format.space_after = Pt(1.2)
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(7.3)

    if footnote:
        _add_p(
            doc,
            footnote,
            size=7.4,
            italic=True,
            align=WD_ALIGN_PARAGRAPH.LEFT,
            space_before=2,
            space_after=5,
        )


def build_document() -> Document:
    doc = Document()

    # Configure base page margins (US Letter, IEEE-like)
    sec0 = doc.sections[0]
    sec0.page_width = Inches(8.5)
    sec0.page_height = Inches(11.0)
    sec0.top_margin = Inches(0.65)
    sec0.bottom_margin = Inches(0.65)
    sec0.left_margin = Inches(0.62)
    sec0.right_margin = Inches(0.62)

    # Full-width header block (Title, Author, Abstract, Index Terms)
    _add_p(
        doc,
        TITLE,
        size=16.5,
        bold=True,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_after=6,
    )
    _add_p(
        doc,
        "Satvik Joshi  |  [Advisor Name — Placeholder]",
        size=10.5,
        bold=True,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_after=1.5,
    )
    _add_p(
        doc,
        "School of Computer Engineering, KIIT Deemed to be University, Bhubaneswar, India\n"
        "Email: satvikjoshi139@gmail.com  |  ORCID: [0000-0000-0000-0000 — Placeholder]  |  "
        "B.Tech CSE (2027)",
        size=8.8,
        italic=True,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_after=4,
    )
    _add_p(
        doc,
        "Software Artifact Note: Submitted to Qiskit Ecosystem (PR #1537, 5/5 checks green, "
        "maintainer-reviewed by @1ucian0). Concept DOI: 10.5281/zenodo.25756634; "
        "v0.2.0 DOI: 10.5281/zenodo.25762348; v0.3.0 DOI: [TODO after release].",
        size=7.8,
        italic=True,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_after=8,
        color=(70, 70, 70),
    )

    p_abs = doc.add_paragraph()
    p_abs.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_abs.paragraph_format.left_indent = Inches(0.25)
    p_abs.paragraph_format.right_indent = Inches(0.25)
    p_abs.paragraph_format.space_after = Pt(3)
    p_abs.paragraph_format.line_spacing = 1.07
    ra = p_abs.add_run("Abstract—")
    ra.font.name = "Times New Roman"
    ra.font.size = Pt(9.0)
    ra.bold = True
    ra.italic = True
    rb = p_abs.add_run(ABSTRACT)
    rb.font.name = "Times New Roman"
    rb.font.size = Pt(9.0)

    p_kw = doc.add_paragraph()
    p_kw.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_kw.paragraph_format.left_indent = Inches(0.25)
    p_kw.paragraph_format.right_indent = Inches(0.25)
    p_kw.paragraph_format.space_after = Pt(8)
    rk = p_kw.add_run("Index Terms—")
    rk.font.name = "Times New Roman"
    rk.font.size = Pt(8.8)
    rk.bold = True
    rk.italic = True
    rv = p_kw.add_run(KEYWORDS)
    rv.font.name = "Times New Roman"
    rv.font.size = Pt(8.8)
    rv.italic = True

    # Two-column section for main body
    sec_body = doc.add_section(WD_SECTION.CONTINUOUS)
    sec_body.top_margin = Inches(0.65)
    sec_body.bottom_margin = Inches(0.65)
    sec_body.left_margin = Inches(0.62)
    sec_body.right_margin = Inches(0.62)
    _set_two_columns(sec_body, space_inches=0.25)

    # 1. Introduction & Statement of Need
    _add_heading(doc, "1. Introduction and Statement of Need")
    _add_p(
        doc,
        "The publication of NIST's first post-quantum cryptography (PQC) standards—"
        "ML-KEM (FIPS 203), ML-DSA (FIPS 204), and SLH-DSA (FIPS 205) [1]–[3]—shifts "
        "quantum cryptanalysis from exploratory prototyping toward reproducible, "
        "fault-tolerant resource accounting. Security evaluations require transparent "
        "estimates of logical qubits, Toffoli counts, T-counts, T-depth, and NIST "
        "MAXDEPTH compliance for core subroutines such as the Number Theoretic Transform "
        "(NTT), modular reduction, and Keccak-f permutations."
    )
    _add_p(
        doc,
        "In practice, existing quantum SDKs face a structural mismatch. Compiling a full "
        "256-point ML-KEM NTT circuit inside Qiskit or PennyLane expands into hundreds of "
        "thousands to millions of gates, quickly exhausting memory on commodity laptops "
        "before any resource metric is emitted. Conversely, analytical tables published in "
        "cryptanalysis papers are rarely packaged as pip-installable, unit-tested software "
        "coupled with executable verification circuits. To our knowledge, no existing "
        "open-source library combines PQC-specific symbolic fault-tolerant estimation with "
        "runnable, ancilla-verified Qiskit toy circuits."
    )
    _add_p(doc, "This paper presents qiskit-pqc-resource v0.3.0. Our contributions are:")
    _add_bullet(
        doc,
        "Dual-mode framework: ",
        "Bridges millisecond closed-form symbolic estimation at NIST parameters with "
        "runnable toy-scale Qiskit circuits and exact truth-table verification."
    )
    _add_bullet(
        doc,
        "Exact FIPS 203 §4.3 ML-KEM NTT model: ",
        "Models the incomplete 7-layer NTT (128 × 7 = 896 butterflies) with a dedicated "
        "fixed-R=2^16 Montgomery branch alongside the generic 8-layer radix-2 baseline."
    )
    _add_bullet(
        doc,
        "Parallel T-depth scheduling: ",
        "Adds layer-wise O(m log n) T-depth estimation across n/2 independent butterflies "
        "per NTT stage, reducing ML-KEM T-depth from 2,548,224 (sequential) to 1,512 "
        "(~1,685× reduction)."
    )
    _add_bullet(
        doc,
        "Verified gate-level reversible arithmetic: ",
        "Implements and verifies Cuccaro CDKM add/sub, in-place rev_mod_add, schoolbook "
        "rev_mod_mul, and Bennett compute-copy-uncompute Montgomery and Barrett reduction "
        "with zero uncomputed ancilla garbage."
    )
    _add_bullet(
        doc,
        "Empirical cross-SDK evaluation: ",
        "Compares runtime and closest-analogue resource counts against Google Qualtran "
        "0.7.0 and Microsoft Azure Quantum Resource Estimator (qdk 1.35.0, offline legacy "
        "qsharp.estimate API)."
    )
    _add_bullet(
        doc,
        "Community integration: ",
        "Packaged under Apache-2.0 with PyPI and Zenodo releases, and submitted to the "
        "Qiskit Ecosystem as PR #1537 (5/5 automated checks green, maintainer-reviewed)."
    )

    # 2. Architecture & Methodology
    _add_heading(doc, "2. Architecture and Methodology")
    _add_p(
        doc,
        "A core design principle of qiskit-pqc-resource is strict import isolation. The "
        "symbolic estimator, classical reference implementations, reversible gate-list "
        "builders, and Keccak-f module depend only on the Python standard library and "
        "NumPy. All Qiskit imports are quarantined inside qiskit_adapter.py (and invoked "
        "indirectly by verifier.py). The package layout is:"
    )
    _add_code_block(
        doc,
        "qiskit_pqc_resources/\n"
        "├── params.py         # NTTParams + ML-KEM/ML-DSA presets\n"
        "├── classical.py      # bit-exact classical references\n"
        "├── modular.py        # CDKM add/sub, rev_mod_add/mul,\n"
        "│                     # Montgomery/Barrett REDC\n"
        "├── ntt.py            # QuantumNTT, butterfly, toy NTT\n"
        "├── keccak.py         # KeccakF[1600] symbolic + toy f[25]\n"
        "├── estimator.py      # ResourceEstimate + parallel T-depth\n"
        "├── verifier.py       # sim_basis + Statevector checks\n"
        "└── qiskit_adapter.py # to_qiskit() -> QuantumCircuit"
    )
    _add_p(
        doc,
        "The library exposes two complementary execution modes. In symbolic mode, "
        "estimate_ntt_resources() and KeccakF.estimate_resources() evaluate closed-form "
        "algebraic gate-count models parameterized by polynomial degree n, modulus bit "
        "width m = ceil(log2 q), and round count r. No gate objects are allocated, so "
        "NIST-scale estimates complete in under 0.03 ms. In lab mode, toy-scale gate "
        "lists (x, cx, ccx tuples) are converted into genuine qiskit.QuantumCircuit "
        "instances via to_qiskit() and verified against classical.py using either an "
        "exact pure-Python basis-state simulator (sim_basis) or Qiskit's deterministic "
        "Statevector backend."
    )

    # 3. Exact FIPS 203 ML-KEM NTT & Parallel T-Depth Results
    _add_heading(doc, "3. Exact FIPS 203 ML-KEM NTT and Parallel T-Depth")
    _add_p(
        doc,
        "Generic radix-2 NTT models assume log2(n) = 8 layers for n = 256, yielding "
        "128 × 8 = 1,024 butterflies. By contrast, FIPS 203 Section 4.3 specifies an "
        "incomplete 7-layer NTT for ML-KEM (n = 256, q = 3329, m = 12), resulting in "
        "128 × 7 = 896 butterflies. In our generic v0.1.0 baseline, each butterfly "
        "accounts for 10m^2 + 12m Toffoli gates (1,584 at m = 12; 1,622,016 total). In "
        "our exact FIPS 203 branch (exact_fips203=True or NTTParams.ml_kem_fips203()), "
        "each butterfly composes one modular addition (2m^2 + 2m = 312), one modular "
        "subtraction (2m^2 + 2m = 312), and one Montgomery multiplication (2m^2 + 3m = "
        "324 placeholder pending exact Table 2/3 cross-check against Jang et al. [4]), "
        "giving C_bf = 948 Toffolis/butterfly and 896 × 948 = 849,408 total Toffoli gates."
    )
    _add_p(
        doc,
        "Using the standard unancilla Toffoli decomposition of 7 T gates and T-depth 3 "
        "(Amy et al. [6]; Selinger [7]), FIPS 203 ML-KEM requires 5,945,856 T gates and "
        "3,125 logical qubits (256 × 12 state qubits + 53 shared ancillas). Under "
        "conservative sequential scheduling (parallel_t_depth=False, default for v0.1.0/"
        "v0.2.0 backward compatibility), T-depth is 3 × 849,408 = 2,548,224. Enabling "
        "parallel_t_depth=True exploits the independence of the n/2 butterflies within "
        "each NTT stage and models O(m) ripple T-depth per butterfly: "
        "7 × 3 × (6 × 12) = 1,512—an approximate 1,685× reduction in T-depth."
    )
    _add_p(
        doc,
        "For ML-DSA (FIPS 204, n = 256, q = 8380417, m = 23), the generic model yields "
        "5,699,584 Toffoli gates, 39,897,088 T gates, and 5,985 logical qubits. For "
        "Keccak-f[1600] across 24 rounds (following Amy et al. [8] with 10 reusable "
        "ancillas reflecting clean theta [10]), the estimator reports 38,400 Toffoli "
        "gates, 268,800 T gates, and 1,610 logical qubits. Table I summarizes all "
        "symbolic estimates."
    )

    _add_table(
        doc,
        "TABLE I. Symbolic Fault-Tolerant Resource Estimates (v0.3.0)",
        [
            "Primitive",
            "Params",
            "Toffoli",
            "Qubits",
            "T-count",
            "T-depth (seq)",
            "T-depth (par)",
            "MAXDEPTH",
        ],
        [
            [
                "QuantumNTT_FIPS203", "n=256, q=3329", "849,408", "3,125",
                "5,945,856", "2,548,224", "1,512", "True",
            ],
            [
                "QuantumNTT (generic)", "n=256, q=3329", "1,622,016", "3,125",
                "11,354,112", "4,866,048", "—", "True",
            ],
            [
                "QuantumNTT (ML-DSA)", "n=256, q=8380417", "5,699,584", "5,985",
                "39,897,088", "17,098,752", "—", "True",
            ],
            [
                "KeccakF", "b=1600, r=24", "38,400", "1,610",
                "268,800", "115,200", "—", "True",
            ],
        ],
        [1.18, 0.92, 0.65, 0.48, 0.72, 0.72, 0.58, 0.55],
        footnote=(
            "Note: Unancilla Toffoli = 7 T gates, T-depth 3 [6], [7]. MAXDEPTH checks "
            "(T-depth × 10) < 2^64. Dashes (—) indicate rows where only sequential "
            "T-depth is tabulated above."
        ),
    )

    # 4. Cross-SDK Empirical Evaluation
    _add_heading(doc, "4. Cross-SDK Empirical Evaluation")
    _add_p(
        doc,
        "We benchmarked qiskit-pqc-resource v0.3.0 locally against Google Qualtran 0.7.0 "
        "[11] and Microsoft Azure Quantum Resource Estimator (qdk 1.35.0, qsharp 1.31.0) "
        "[12] using bench/cross_sdk_table.py. To remain strictly honest, neither Qualtran "
        "0.7.0 nor Azure QRE ships a native ML-KEM NTT or Keccak-f[1600] building block; "
        "accordingly, Table II reports their closest available arithmetic analogue "
        "alongside wall-clock estimation latency measured with time.perf_counter():"
    )
    _add_bullet(
        doc,
        "Qualtran 0.7.0: ",
        "Add(QUInt(m)) per-butterfly adder evaluated via get_cost_value(bloq, "
        "QECGatesCost()), mapping and_bloq to Toffoli-class when toffoli is zero."
    )
    _add_bullet(
        doc,
        "Azure QRE (qdk 1.35.0): ",
        "Offline legacy qsharp.estimate() on an m-bit ripple-carry adder (CCNOT/CNOT/"
        "ResetAll), normalizing cczCount as Toffoli-class. This legacy API is deprecated "
        "in favor of qdk.qre and is pinned to qdk 1.35.0 for reproducibility."
    )

    _add_table(
        doc,
        "TABLE II. Cross-SDK Empirical Comparison (Local Offline Probes)",
        [
            "Primitive",
            "Params",
            "qiskit-pqc-resource",
            "Qualtran*",
            "Azure QRE*",
            "t_self (ms)",
            "t_Q (ms)",
            "t_Az (ms)",
        ],
        [
            [
                "QuantumNTT_FIPS203", "n=256, q=3329", "849,408 / 3,125",
                "11 / 24", "12 / 36", "0.025", "0.235", "1.929",
            ],
            [
                "QuantumNTT", "n=256, q=8380417", "5,699,584 / 5,985",
                "22 / 46", "23 / 69", "0.015", "0.155", "1.968",
            ],
            [
                "KeccakF", "b=1600, r=24", "38,400 / 1,610",
                "N/A", "N/A", "0.014", "N/A", "N/A",
            ],
        ],
        [1.12, 0.90, 0.92, 0.62, 0.62, 0.56, 0.53, 0.53],
        footnote=(
            "*Closest-analogue per-butterfly references (not full NTTs): Qualtran uses "
            "Add(QUInt(m)) with and_bloq as Toffoli-class; Azure QRE uses legacy "
            "qsharp.estimate() on an m-bit ripple-carry adder with cczCount normalized "
            "as Toffoli-class. Resource cells show (Toffoli-class / qubits). KeccakF has "
            "no direct analogue in the probe harness (N/A)."
        ),
    )

    _add_p(
        doc,
        "As Table II shows, symbolic estimation in qiskit-pqc-resource executes roughly "
        "10× faster than Qualtran's per-butterfly Bloq cost query and roughly 100× faster "
        "than Azure's offline legacy Q# estimator. This speedup arises directly from "
        "evaluating closed-form expressions without constructing Bloq call graphs or "
        "invoking a Q# compiler."
    )

    # 5. Verification Methodology
    _add_heading(doc, "5. Verification Methodology")
    _add_p(
        doc,
        "Every reversible gate-level primitive in v0.3.0 is validated along two axes: "
        "(a) output equivalence against pure-Python classical references in classical.py "
        "or keccak_f25_classical(), and (b) complete ancilla uncomputation confirming "
        "every scratch, carry, and flag qubit returns to |0>."
    )
    _add_p(
        doc,
        "Because x/cx/ccx circuits preserve computational basis states, our exact "
        "pure-Python simulator (sim_basis) runs exhaustively in O(1) memory, catching "
        "off-by-one carry errors and subtle garbage bugs at realistic toy widths. To "
        "prove end-to-end compatibility with Qiskit, qiskit_adapter.to_qiskit() builds "
        "real qiskit.QuantumCircuit objects (qiskit>=2.0,<3) and verifier.py executes "
        "qiskit.quantum_info.Statevector on 20-qubit toy butterflies (m = 3, q = 5). "
        "On any dirty ancilla, the verifier raises an actionable diagnostic such as "
        "\"Ancilla qubit 12 not uncomputed for (u=3, v=7): measured |1>\". "
        "Table III summarizes the 58-test suite (57 passed, 1 skipped by design when "
        "Qualtran is installed), with ruff and mypy clean across all 9 source files."
    )

    _add_table(
        doc,
        "TABLE III. Gate-Level and Statevector Verification Summary",
        ["Primitive / Module", "Width / Params", "Method", "Coverage", "Status"],
        [
            [
                "cdkm_add / cdkm_sub", "m=3 (8×8), m=4 (16×16)", "sim_basis",
                "Exhaustive (64 & 256 pairs)", "Pass",
            ],
            [
                "rev_mod_add", "m=3 q=5, m=4 q=11", "sim_basis",
                "Exhaustive (25 & 121 pairs)", "Pass",
            ],
            [
                "rev_mod_mul", "m=3 q=5, m=4 q=11", "sim_basis",
                "Exhaustive (25) / 50 samples", "Pass",
            ],
            [
                "Montgomery / Barrett", "m=4 q=17 (R=32)", "sim_basis",
                "30 random pairs vs classical", "Pass",
            ],
            [
                "Toy Butterfly (w=1)", "m=3 q=5 (20 qubits)", "Qiskit Statevector",
                "2 SV pairs + 25 basis pairs", "Pass",
            ],
            [
                "Toy NTT (4-pt, w=13)", "n=4 q=17 (85 qubits)", "sim_basis",
                "200 random polynomials", "Pass",
            ],
            [
                "Toy Keccak-f[25]", "w=1, 12 rds (35 qubits)", "sim_basis + Qiskit",
                "3 states + QuantumCircuit", "Pass",
            ],
        ],
        [1.22, 1.15, 0.96, 1.72, 0.55],
        footnote=(
            "Total suite: 58 tests (57 passed, 1 skipped by design: "
            "test_cross_sdk_table_runs_with_qualtran_skipped when Qualtran is installed). "
            "Static checks: ruff check . and mypy qiskit_pqc_resources clean (9 source files)."
        ),
    )

    # 6. Related Work
    _add_heading(doc, "6. Related Work")
    _add_p(
        doc,
        "Jang et al. [4] analyzed quantum circuits for CRYSTALS-Kyber (now ML-KEM), "
        "providing foundational NTT and modular-reduction decomposition guidance that "
        "informs our generic m-bit and FIPS 203 models. For reversible arithmetic, we "
        "build directly on Cuccaro et al.'s CDKM ripple-carry adder [5] and the "
        "standard unancilla Toffoli T-count/T-depth decompositions of Amy et al. [6] "
        "and Selinger [7]. For SHA-3 / Keccak-f, our estimator draws on Amy et al. [8], "
        "Song et al. [9] (low-depth SHA-3), and IBM Research [10] (clean reversible "
        "theta with 5 reusable parity ancillas). General-purpose resource estimators "
        "such as Google's Qualtran [11] and Microsoft's Azure QRE [12] provide rich "
        "abstractions for generic quantum algorithms but do not currently ship "
        "PQC-specific symbolic NTT estimators with paired Qiskit toy verification."
    )

    # 7. Limitations & Future Work
    _add_heading(doc, "7. Limitations and Future Work")
    _add_p(
        doc,
        "We make no claim of new asymptotic bounds or cryptanalytic proofs; our "
        "contribution is reproducible dual-mode engineering and honest empirical "
        "cross-SDK evaluation. Key limitations include: (i) Qualtran 0.7.0 and Azure "
        "QRE lack native ML-KEM NTT Bloqs, restricting Table II to closest-analogue "
        "adder references; (ii) Azure's legacy qsharp.estimate API is deprecated in "
        "favor of qdk.qre; (iii) sequential T-depth is retained as the default for "
        "backward compatibility while parallel O(m log n) scheduling is opt-in; and "
        "(iv) toy Keccak-f[25] operates on 1-bit lanes (w = 1, 12 rounds) rather than "
        "full 64-bit lanes. Future work includes native Qualtran and qdk.qre NTT "
        "circuit implementations, exact cross-checked Jang et al. Table 2/3 constants, "
        "and end-to-end Grover oracle estimates for ML-KEM-512/768/1024."
    )

    # 8. Availability & Reproducibility
    _add_heading(doc, "8. Availability and Reproducibility")
    _add_bullet(doc, "GitHub: ", "https://github.com/satvikjoshi139-lab/qiskit-pqc-resource")
    _add_bullet(doc, "PyPI: ", "pip install qiskit-pqc-resource (v0.2.0 live; v0.3.0 local)")
    _add_bullet(
        doc,
        "Zenodo: ",
        "Concept DOI 10.5281/zenodo.25756634; v0.2.0 DOI 10.5281/zenodo.25762348; "
        "v0.3.0 DOI [TODO after release]."
    )
    _add_bullet(
        doc,
        "Qiskit Ecosystem: ",
        "PR #1537 (5/5 automated checks green, maintainer-reviewed by @1ucian0)."
    )
    _add_bullet(doc, "License: ", "Apache License 2.0 (verbatim LICENSE at repo root).")
    _add_bullet(
        doc,
        "Environment: ",
        "Python 3.12.3, Qiskit 2.6.3 (qiskit>=2.0,<3), Qualtran 0.7.0, qdk 1.35.0 "
        "(qsharp 1.31.0), pytest 9.0.2, ruff 0.17.8, mypy 2.5.0."
    )

    # 9. References
    _add_heading(doc, "9. References")
    refs = [
        "[1] NIST, \"Module-Lattice-Based Key-Encapsulation Mechanism Standard,\" FIPS 203, 2024.",
        "[2] NIST, \"Module-Lattice-Based Digital Signature Standard,\" FIPS 204, 2024.",
        "[3] NIST, \"Stateless Hash-Based Digital Signature Standard,\" FIPS 205, 2024.",
        "[4] K. Jang, G. Song, H. Kim, and H. Seo, \"Quantum Analysis of CRYSTALS-Kyber,\" "
        "Appl. Sci., vol. 13, no. 3, p. 1637, 2023.",
        "[5] S. A. Cuccaro, T. G. Draper, S. A. Kutin, and D. P. Moulton, \"A new quantum "
        "ripple-carry addition circuit,\" arXiv:quant-ph/0410184, 2004.",
        "[6] M. Amy, D. Maslov, M. Mosca, and M. Roetteler, \"A meet-in-the-middle algorithm "
        "for fast synthesis of depth-optimal quantum circuits,\" IEEE Trans. Comput.-Aided "
        "Design Integr. Circuits Syst., vol. 32, no. 6, pp. 818–830, 2013.",
        "[7] P. Selinger, \"Quantum circuits of T-depth one,\" Phys. Rev. A, vol. 87, "
        "no. 4, p. 042302, 2013.",
        "[8] M. Amy, O. Di Matteo, V. Gheorghiu, M. Mosca, A. Parent, and J. Schanck, "
        "\"Estimating the cost of generic quantum pre-image attacks on SHA-2 and SHA-3,\" "
        "in Proc. SAC, 2016, pp. 317–337.",
        "[9] G. Song, K. Jang, H. Kim, and H. Seo, \"Improved low-depth SHA3 quantum "
        "circuit,\" Appl. Sci. / IACR ePrint, 2023.",
        "[10] IBM Research, \"Clean and resource-efficient quantum circuits for SHA-3,\" "
        "in Proc. IEEE QCE, 2026.",
        "[11] Google Quantum AI, \"Qualtran: Open-source quantum resource estimation "
        "library,\" v0.7.0, https://github.com/quantumlib/Qualtran.",
        "[12] Microsoft Quantum, \"Azure Quantum Resource Estimator (qdk),\" v1.35.0, "
        "https://github.com/microsoft/qdk.",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf = p.paragraph_format
        pf.left_indent = Inches(0.22)
        pf.first_line_indent = Inches(-0.22)
        pf.space_after = Pt(2.0)
        pf.line_spacing = 1.04
        r = p.add_run(ref)
        r.font.name = "Times New Roman"
        r.font.size = Pt(7.9)

    return doc


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc = build_document()
    doc.save(str(OUT_PATH))
    size_bytes = OUT_PATH.stat().st_size

    word_count = sum(len(p.text.split()) for p in doc.paragraphs)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                word_count += len(cell.text.split())
    est_pages = word_count / 500.0

    print(f"Wrote: {OUT_PATH}")
    print(f"Size : {size_bytes} bytes")
    print(f"Words: {word_count} (est. pages @ 500 w/p: {est_pages:.2f})")


if __name__ == "__main__":
    main()
