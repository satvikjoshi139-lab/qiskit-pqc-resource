"""Reversible modular arithmetic primitives and symbolic reduction estimators.

Framework-agnostic core: does not import Qiskit.

Gate-level scope (v0.1.0, Phase 2):
    - ``cdkm_add``: Cuccaro CDKM MAJ/UMA in-place ripple-carry adder
      ``b_reg <- (a + b) mod 2^k``, optional ``cout ^= carry_out``.
    - ``cdkm_sub``: True two's-complement in-place ripple-carry subtractor
      ``b_reg <- (b - a) mod 2^k``, optional ``borrow ^= (1 if b < a else 0)``.
    - ``rev_mod_add`` / ``rev_mod_mul``: deferred to Phase 3
      (raise ``NotImplementedError``).
    - ``MontgomeryReduction`` / ``BarrettReduction``: ``estimate()``-only in
      v0.1.0; ``build_gate_level()`` raises ``NotImplementedError``.

Toffoli decomposition choice:
    Unancilla Toffoli = 7 T gates, T-depth 3 (Amy et al. 2013 / Selinger 2013).
    (Alternative: Jones 2013 uses 4 T gates + 1 clean ancilla per Toffoli.)

Resource formula citation:
    Jang et al. 2023, Appl. Sci. 13(3), 1637.
"""

from __future__ import annotations

from qiskit_pqc_resources.estimator import ResourceEstimate
from qiskit_pqc_resources.params import NTTParams

GateOp = tuple[str, tuple[int, ...]]

TOFFOLI_T_COUNT: int = 7  # Amy et al. 2013 / Selinger 2013 (unancilla)
TOFFOLI_T_DEPTH: int = 3  # Amy et al. 2013 / Selinger 2013 (unancilla)


def _effective_bit_width(params: NTTParams) -> int:
    """Return ``m = max(params.bit_width, params.q.bit_length())``.

    Ensures toy parameters keep their circuit width while ML-KEM (q=3329) uses
    m=12 and ML-DSA (q=8380417) uses m=23.
    """
    return max(params.bit_width, params.q.bit_length())


def _maj(c: int, b: int, a: int) -> list[GateOp]:
    """Cuccaro CDKM Majority (MAJ) gate."""
    return [
        ("cx", (a, b)),
        ("cx", (a, c)),
        ("ccx", (c, b, a)),
    ]


def _uma(c: int, b: int, a: int) -> list[GateOp]:
    """Cuccaro CDKM UnMajority and Add (UMA) gate."""
    return [
        ("ccx", (c, b, a)),
        ("cx", (a, c)),
        ("cx", (c, b)),
    ]


def cdkm_add(
    a_reg: list[int],
    b_reg: list[int],
    cin: int,
    cout: int | None = None,
) -> list[GateOp]:
    """In-place Cuccaro CDKM ripple-carry adder: ``b_reg <- (a + b + cin) mod 2^k``.

    Preserves ``a_reg`` and ``cin``. If ``cout`` is provided, XORs the
    carry-out bit into ``cout`` (polarity: ``cout`` flips iff
    ``a + b + cin >= 2^k``).
    """
    if len(a_reg) != len(b_reg):
        raise ValueError(f"Register lengths must match: {len(a_reg)} vs {len(b_reg)}")
    k = len(a_reg)
    if k == 0:
        return []
    ops: list[GateOp] = []
    ops.extend(_maj(cin, b_reg[0], a_reg[0]))
    for i in range(1, k):
        ops.extend(_maj(a_reg[i - 1], b_reg[i], a_reg[i]))
    if cout is not None:
        ops.append(("cx", (a_reg[k - 1], cout)))
    for i in range(k - 1, 0, -1):
        ops.extend(_uma(a_reg[i - 1], b_reg[i], a_reg[i]))
    ops.extend(_uma(cin, b_reg[0], a_reg[0]))
    return ops


def cdkm_sub(
    a_reg: list[int],
    b_reg: list[int],
    cin: int,
    borrow: int | None = None,
) -> list[GateOp]:
    """In-place two's-complement ripple-carry subtractor: ``b_reg <- (b - a) mod 2^k``.

    Computes ``b + (~a) + 1 = 2^k + (b - a)`` using ``cdkm_add`` with ``cin``
    temporarily toggled to ``|1>`` and ``a_reg`` temporarily X-masked.

    Preserves ``a_reg`` and ``cin`` (assuming ``cin`` starts in ``|0>``).
    If ``borrow`` is provided, XORs the true borrow bit into ``borrow``:
        - ``borrow`` flips to ``|1>`` (from ``|0>``) iff ``b < a``
          (since ``carry_out(b + ~a + 1) == 0`` iff ``b < a``).
        - ``borrow`` stays ``|0>`` iff ``b >= a``.
    """
    if len(a_reg) != len(b_reg):
        raise ValueError(f"Register lengths must match: {len(a_reg)} vs {len(b_reg)}")
    k = len(a_reg)
    if k == 0:
        return []
    ops: list[GateOp] = []
    ops.append(("x", (cin,)))
    for qbit in a_reg:
        ops.append(("x", (qbit,)))
    ops.extend(cdkm_add(a_reg, b_reg, cin, cout=borrow))
    if borrow is not None:
        ops.append(("x", (borrow,)))
    for qbit in a_reg:
        ops.append(("x", (qbit,)))
    ops.append(("x", (cin,)))
    return ops


def rev_mod_add(
    a_reg: list[int],
    b_reg: list[int],
    q: int,
    ancillas: list[int],
) -> list[GateOp]:
    """Deferred to Phase 3 (clean compare-subtract-add with flag uncomputation)."""
    raise NotImplementedError(
        "modular add requires clean compare-subtract-add; deferred to Phase 3. "
        "Use cdkm_add / cdkm_sub in Phase 2."
    )


def rev_mod_mul(
    a_reg: list[int],
    b_reg: list[int],
    out_reg: list[int],
    q: int,
    ancillas: list[int],
) -> list[GateOp]:
    """Deferred to Phase 3 (requires non-aliased scratch and controlled modular add)."""
    raise NotImplementedError(
        "Schoolbook modular multiplier requires non-aliased scratch and controlled "
        "modular add; deferred to Phase 3."
    )


class MontgomeryReduction:
    """Montgomery modular reduction (estimate-only in v0.1.0)."""

    @staticmethod
    def build_gate_level(params: NTTParams) -> list[GateOp]:
        """Not implemented in v0.1.0; use ``estimate()`` for symbolic counts."""
        raise NotImplementedError(
            "Toy gate-level Montgomery/Barrett decomposition deferred to v0.2; "
            "use estimate() for symbolic counts."
        )

    @staticmethod
    def estimate(params: NTTParams) -> ResourceEstimate:
        """Estimate gate counts for generic ``m``-bit Montgomery reduction.

        Formula source: Jang et al. 2023, Appl. Sci. 13(3), 1637.
        Uses generic ``m = max(params.bit_width, params.q.bit_length())`` (NOT
        fixed-R=2^16 ML-KEM-tuned constants) and unancilla Toffoli decomposition
        (7 T gates, T-depth 3; Amy et al. 2013 / Selinger 2013).

        T-depth is reported as the conservative sequential upper bound
        ``3 * toffoli_count``.

        TODO: Replace conservative sequential ``t_depth`` with parallelized
        T-depth scheduling and add ML-KEM-specific fixed-R=2^16 constants from
        Jang et al. 2023, Appl. Sci. 13(3), 1637 Table 2 (documented in
        ECOSYSTEM_PR.md).
        """
        m = _effective_bit_width(params)
        toffoli = 2 * m * m + 3 * m
        t_count = TOFFOLI_T_COUNT * toffoli
        t_depth = TOFFOLI_T_DEPTH * toffoli
        cnot = 4 * m * m + 6 * m
        ancilla = 2 * m + 1
        logical = 2 * m + ancilla
        depth = 8 * m * m + 10 * m
        return ResourceEstimate.from_gate_counts(
            primitive="MontgomeryReduction",
            algorithm=f"n={params.n},q={params.q}",
            logical_qubits=logical,
            toffoli_count=toffoli,
            t_count=t_count,
            t_depth=t_depth,
            cnot_count=cnot,
            ancilla_qubits=ancilla,
            depth=depth,
            notes=(
                f"Generic m={m} (not q-tuned); unancilla Toffoli=7T/T-depth 3; "
                "t_depth is sequential upper bound. Ref: Jang et al. 2023, Appl. Sci. 13(3), 1637."
            ),
        )


class BarrettReduction:
    """Barrett modular reduction (estimate-only in v0.1.0)."""

    @staticmethod
    def build_gate_level(params: NTTParams) -> list[GateOp]:
        """Not implemented in v0.1.0; use ``estimate()`` for symbolic counts."""
        raise NotImplementedError(
            "Toy gate-level Montgomery/Barrett decomposition deferred to v0.2; "
            "use estimate() for symbolic counts."
        )

    @staticmethod
    def estimate(params: NTTParams) -> ResourceEstimate:
        """Estimate gate counts for generic ``m``-bit Barrett reduction.

        Formula source: Jang et al. 2023, Appl. Sci. 13(3), 1637.
        Uses generic ``m = max(params.bit_width, params.q.bit_length())`` (NOT
        q-specific reciprocal shift savings) and unancilla Toffoli decomposition
        (7 T gates, T-depth 3; Amy et al. 2013 / Selinger 2013).

        T-depth is reported as the conservative sequential upper bound
        ``3 * toffoli_count``.

        TODO: Replace conservative sequential ``t_depth`` with parallelized
        T-depth scheduling and add q=3329-specific Barrett shift savings from
        Jang et al. 2023, Appl. Sci. 13(3), 1637 (documented in ECOSYSTEM_PR.md).
        """
        m = _effective_bit_width(params)
        toffoli = 2 * m * m + 4 * m
        t_count = TOFFOLI_T_COUNT * toffoli
        t_depth = TOFFOLI_T_DEPTH * toffoli
        cnot = 4 * m * m + 8 * m
        ancilla = 2 * m + 2
        logical = 2 * m + ancilla
        depth = 9 * m * m + 12 * m
        return ResourceEstimate.from_gate_counts(
            primitive="BarrettReduction",
            algorithm=f"n={params.n},q={params.q}",
            logical_qubits=logical,
            toffoli_count=toffoli,
            t_count=t_count,
            t_depth=t_depth,
            cnot_count=cnot,
            ancilla_qubits=ancilla,
            depth=depth,
            notes=(
                f"Generic m={m} (not q-tuned); unancilla Toffoli=7T/T-depth 3; "
                "t_depth is sequential upper bound. Ref: Jang et al. 2023, Appl. Sci. 13(3), 1637."
            ),
        )
