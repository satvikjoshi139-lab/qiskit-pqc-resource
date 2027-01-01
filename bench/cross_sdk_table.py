"""Generate markdown comparison table of symbolic PQC resource estimates.

Optionally compares against Google Qualtran (``Add(QUInt(m))`` per-butterfly
analogue) and Microsoft Azure Quantum Resource Estimator (legacy
``qsharp.estimate`` via ``qdk 1.35.0``, offline, ``m``-bit ripple-carry adder
reference) when those packages are installed; otherwise prints a fallback
notice and emits ``N/A`` cells.

Run from repo root:
    python bench\\cross_sdk_table.py

Writes output to ``bench/comparison_table.md``.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path

from qiskit_pqc_resources.estimator import ResourceEstimate, estimate_ntt_resources
from qiskit_pqc_resources.keccak import KeccakF
from qiskit_pqc_resources.params import NTTParams


def _probe_qualtran() -> bool:
    """Return True if Google Qualtran is importable."""
    try:
        import qualtran  # type: ignore[import-not-found]  # noqa: F401
    except ImportError:
        return False
    return True


def _probe_azure_quantum() -> bool:
    """Return True if ``qdk.qsharp`` is importable."""
    try:
        from qdk import qsharp  # type: ignore[import-not-found]  # noqa: F401
    except ImportError:
        return False
    return True


def run_qualtran_reference(m: int) -> dict[str, float | int] | None:
    """Measure a Qualtran ``Add(QUInt(m))`` per-butterfly adder reference.

    Uses ``and_bloq`` as Toffoli-class when ``toffoli`` is absent/zero
    (Qualtran 0.7.0 decomposes ``Add`` using ``And`` gates).
    Returns ``None`` if Qualtran is not installed.
    """
    try:
        from qualtran import QUInt  # type: ignore[import-not-found]
        from qualtran.bloqs.arithmetic import Add  # type: ignore[import-not-found]
        from qualtran.resource_counting import (  # type: ignore[import-not-found]
            QECGatesCost,
            get_cost_value,
        )
    except ImportError:
        return None

    bloq = Add(QUInt(m))
    t0 = time.perf_counter()
    costs = get_cost_value(bloq, QECGatesCost())
    runtime_ms = (time.perf_counter() - t0) * 1000.0

    toffoli_raw = getattr(costs, "toffoli", 0) or 0
    and_raw = getattr(costs, "and_bloq", 0) or 0
    clifford_raw = getattr(costs, "clifford", 0) or 0
    toffoli_class = int(toffoli_raw) if toffoli_raw else int(and_raw)
    qubits = int(bloq.signature.n_qubits())
    return {
        "toffoli": toffoli_class,
        "qubits": qubits,
        "clifford": int(clifford_raw),
        "runtime_ms": runtime_ms,
    }


def run_azure_qre_reference(m: int) -> dict[str, float | int] | None:
    """Measure an Azure QRE offline ripple-carry adder reference (width ``m``).

    Uses legacy ``qsharp.estimate`` (via ``qdk 1.35.0``, offline without an
    Azure account). Normalizes ``cczCount`` as Toffoli-class.
    Returns ``None`` if ``qdk.qsharp`` is unavailable or estimation fails.
    """
    try:
        from qdk import qsharp  # type: ignore[import-not-found]
    except ImportError:
        return None

    op_name = f"AddRef{m}"
    last = m - 1
    loop_end = m - 2
    qsharp.eval(
        f"""
operation {op_name}() : Unit {{
    use a = Qubit[{m}];
    use b = Qubit[{m}];
    use c = Qubit[{m}];
    for i in 0..{loop_end} {{
        CCNOT(a[i], b[i], c[i + 1]);
        CNOT(a[i], b[i]);
    }}
    CCNOT(a[{last}], b[{last}], c[0]);
    ResetAll(a + b + c);
}}
"""
    )
    t0 = time.perf_counter()
    try:
        res = qsharp.estimate(f"{op_name}()")
    except Exception:
        return None
    runtime_ms = (time.perf_counter() - t0) * 1000.0

    lc = res.get("logicalCounts", {}) if isinstance(res, dict) else {}
    ccz_count = int(lc.get("cczCount", 0))
    t_count = int(lc.get("tCount", 0))
    qubits = int(lc.get("numQubits", 0))
    return {
        "toffoli": ccz_count,
        "ccz_count": ccz_count,
        "t_count": t_count,
        "qubits": qubits,
        "runtime_ms": runtime_ms,
    }


def _gf2m_stub_estimate(m: int) -> ResourceEstimate:
    """GF(2^m) binary-field multiplier stub.

    Phase 4 stub; exact Karatsuba/Mastrovito constants TODO.
    """
    toffoli = m * m
    return ResourceEstimate.from_gate_counts(
        primitive="GF(2^m)",
        algorithm=f"m={m}",
        logical_qubits=3 * m,
        toffoli_count=toffoli,
        t_count=7 * toffoli,
        t_depth=3 * toffoli,
        cnot_count=2 * toffoli,
        ancilla_qubits=m,
        depth=4 * toffoli,
        notes="Stub; Karatsuba/Mastrovito constants TODO",
    )


def build_table_markdown() -> str:
    has_qualtran = _probe_qualtran()
    has_azure = _probe_azure_quantum()
    if not has_qualtran:
        print("Qualtran not installed — skipping external comparison")
    if not has_azure:
        print("Azure Quantum not installed — skipping external comparison")

    q_cache: dict[int, dict[str, float | int] | None] = {}
    a_cache: dict[int, dict[str, float | int] | None] = {}

    def _get_qualtran(m: int) -> dict[str, float | int] | None:
        if m not in q_cache:
            q_cache[m] = run_qualtran_reference(m) if has_qualtran else None
        return q_cache[m]

    def _get_azure(m: int) -> dict[str, float | int] | None:
        if m not in a_cache:
            a_cache[m] = run_azure_qre_reference(m) if has_azure else None
        return a_cache[m]

    jobs: list[tuple[Callable[[], ResourceEstimate], int | None]] = [
        (lambda: _gf2m_stub_estimate(256), None),
        (lambda: _gf2m_stub_estimate(512), None),
        (lambda: _gf2m_stub_estimate(1024), None),
        (lambda: _gf2m_stub_estimate(4096), None),
        (lambda: estimate_ntt_resources(NTTParams.ml_kem()), 12),
        (
            lambda: estimate_ntt_resources(
                NTTParams.ml_kem_fips203(), exact_fips203=True, parallel_t_depth=True
            ),
            12,
        ),
        (lambda: estimate_ntt_resources(NTTParams.ml_dsa()), 23),
        (lambda: KeccakF.estimate_resources(width_bits=1600, rounds=24), None),
    ]

    lines = [
        "# Symbolic PQC Resource Comparison Table",
        "",
        "Generated by `bench/cross_sdk_table.py`.",
        "",
        (
            "| primitive | params | qiskit-pqc-resource (Toffoli / qubits) "
            "| Qualtran | Azure | runtime_ms | runtime_ms_qualtran "
            "| runtime_ms_azure | t_depth | nist_maxdepth_ok | notes |"
        ),
        "| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | :---: | --- |",
    ]
    for fn, ref_m in jobs:
        t0 = time.perf_counter()
        est = fn()
        runtime_ms = (time.perf_counter() - t0) * 1000.0
        notes = est.notes

        if ref_m is None:
            q_col = "N/A (no analogue)"
            a_col = "N/A (no analogue)"
            q_ms = "N/A"
            a_ms = "N/A"
        else:
            q_res = _get_qualtran(ref_m)
            if q_res is not None:
                q_col = f"{int(q_res['toffoli'])} / {int(q_res['qubits'])}"
                q_ms = f"{float(q_res['runtime_ms']):.3f}"
                notes += (
                    f" Qualtran Add(QUInt({ref_m})) per-bf analogue (and_bloq=Toffoli-class)."
                )
            else:
                q_col = "N/A"
                q_ms = "N/A"

            a_res = _get_azure(ref_m)
            if a_res is not None:
                a_col = f"{int(a_res['toffoli'])} / {int(a_res['qubits'])}"
                a_ms = f"{float(a_res['runtime_ms']):.3f}"
                notes += (
                    " Azure QRE legacy qsharp.estimate (qdk 1.35.0; deprecated; offline), "
                    "cczCount normalized as Toffoli-class; NTT has no native Azure Q# "
                    f"analogue so a {ref_m}-bit ripple-carry adder reference is used."
                )
            else:
                a_col = "N/A"
                a_ms = "N/A"

        lines.append(
            f"| {est.primitive} | {est.algorithm} | "
            f"{est.toffoli_count} / {est.logical_qubits} | "
            f"{q_col} | {a_col} | {runtime_ms:.3f} | {q_ms} | {a_ms} | "
            f"{est.t_depth} | {est.nist_maxdepth_ok} | {notes} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    out_path = Path(__file__).resolve().parent / "comparison_table.md"
    out_path.write_text(build_table_markdown(), encoding="utf-8")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
