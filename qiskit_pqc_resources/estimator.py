"""ResourceEstimate dataclass and symbolic estimation helpers.

Framework-agnostic core: does not import Qiskit.

Formula constants: modular add/sub/twiddle terms (2m^2+2m each) and
2x MontgomeryReduction (2m^2+3m each) follow Jang et al. 2023, Appl. Sci.
13(3), 1637 (generic m-bit upper bounds consistent with Phase 2 CDKM
add/sub primitives). The 2-Montgomery term in the per-butterfly formula
matches MontgomeryReduction.estimate(params).toffoli_count * 2.
"""

from __future__ import annotations

from dataclasses import dataclass

from qiskit_pqc_resources.params import NTTParams

# TODO: make configurable for specific surface-code distance / magic-state factory layouts.
MAGIC_FACTORY_OVERHEAD: int = 10
NIST_MAXDEPTH: int = 1 << 64
TOFFOLI_T_COUNT: int = 7  # Amy et al. 2013 / Selinger 2013 (unancilla)
TOFFOLI_T_DEPTH: int = 3  # Amy et al. 2013 / Selinger 2013 (unancilla)


@dataclass(frozen=True)
class ResourceEstimate:
    """Symbolic quantum resource estimate for a cryptographic primitive."""

    primitive: str
    algorithm: str
    logical_qubits: int
    toffoli_count: int
    t_count: int
    t_depth: int
    cnot_count: int
    ancilla_qubits: int
    depth: int
    nist_maxdepth_ok: bool
    notes: str = ""

    @classmethod
    def from_gate_counts(
        cls,
        *,
        primitive: str,
        algorithm: str,
        logical_qubits: int,
        toffoli_count: int,
        t_count: int,
        t_depth: int,
        cnot_count: int,
        ancilla_qubits: int,
        depth: int,
        notes: str = "",
        magic_factory_overhead: int = MAGIC_FACTORY_OVERHEAD,
    ) -> ResourceEstimate:
        """Construct a ``ResourceEstimate`` and compute ``nist_maxdepth_ok``."""
        nist_ok = (t_depth * magic_factory_overhead) < NIST_MAXDEPTH
        return cls(
            primitive=primitive,
            algorithm=algorithm,
            logical_qubits=logical_qubits,
            toffoli_count=toffoli_count,
            t_count=t_count,
            t_depth=t_depth,
            cnot_count=cnot_count,
            ancilla_qubits=ancilla_qubits,
            depth=depth,
            nist_maxdepth_ok=nist_ok,
            notes=notes,
        )


def estimate_ntt_resources(
    params: NTTParams,
    *,
    exact_fips203: bool = False,
) -> ResourceEstimate:
    """Estimate symbolic quantum resources for a radix-2 Cooley-Tukey NTT.

    When ``exact_fips203=True`` or ``params == NTTParams.ml_kem_fips203()``,
    uses the FIPS 203 §4.3 incomplete 7-layer ML-KEM NTT model (896 butterflies,
    ``m = 12``, fixed ``R = 2^16`` Montgomery multiply instead of generic
    2-reduction butterfly):
        - ``total_butterflies = 128 * 7 = 896``
        - Per-butterfly Toffoli count ``C_bf = 6*m^2 + 7*m = 948``:
            * 1 modular add: ``2*m^2 + 2*m = 312``
            * 1 modular sub: ``2*m^2 + 2*m = 312``
            * 1 Montgomery multiply (fixed ``R = 2^16``): ``2*m^2 + 3*m = 324``
          TODO: Verify exact fixed-R=2^16 table/equation number in Jang et al.
          2023, Appl. Sci. 13(3), 1637.
        - Returns ``ResourceEstimate(primitive="QuantumNTT_FIPS203", ...)``.

    Otherwise, uses the generic full radix-2 closed-form model in terms of
    ``n = params.n`` and ``m = params.q.bit_length()`` (``m=12`` for ML-KEM
    ``q=3329``; ``m=23`` for ML-DSA ``q=8380417``).

    Citation:
        Jang et al. 2023, Appl. Sci. 13(3), 1637.

    Generic formula breakdown:
        - ``layers = log2(n)`` (full radix-2 NTT; ``8`` for ``n=256``).
        - ``total_butterflies = (n // 2) * layers`` (``1024`` for ``n=256``).
        - Per-butterfly Toffolis (generic ``m``-bit upper bound):
            * 1 modular add: ``2*m^2 + 2*m``
            * 1 modular sub: ``2*m^2 + 2*m``
            * 2 Montgomery reductions: ``2 * (2*m^2 + 3*m) = 4*m^2 + 6*m``
              (matches ``2 * MontgomeryReduction.estimate(params).toffoli_count``)
            * 1 twiddle multiply: ``2*m^2 + 2*m``
            * Total per butterfly: ``10*m^2 + 12*m``
          TODO: Refine constants from exact Jang et al. 2023 Table 2/3 counts
          and add optional Barrett-reduction butterfly variant.
        - ``t_count = 7 * toffoli_count`` (unancilla Toffoli; Amy et al. 2013).
        - ``t_depth = 3 * toffoli_count`` (conservative sequential upper bound).
          TODO: Replace sequential ``t_depth`` with parallel layer schedule.
        - ``cnot_count = 2 * toffoli_count``
        - ``depth = 4 * toffoli_count``
        - ``ancilla_qubits = 4 * m + 5`` (shared scratch/flags matching Phase 3 layout).
        - ``logical_qubits = n * m + ancilla_qubits``
        - ``nist_maxdepth_ok = (t_depth * MAGIC_FACTORY_OVERHEAD) < 2**64``
    """
    use_fips203 = exact_fips203 or (params == NTTParams.ml_kem_fips203())
    m = params.q.bit_length()

    if use_fips203:
        total_butterflies = (params.n // 2) * 7
        mod_add_toffoli = 2 * m * m + 2 * m
        mod_sub_toffoli = 2 * m * m + 2 * m
        # Fixed R = 2^16 Montgomery multiply placeholder; exact Table 2/3 ref TODO.
        mont_mul_toffoli = 2 * m * m + 3 * m
        per_butterfly_toffoli = mod_add_toffoli + mod_sub_toffoli + mont_mul_toffoli
        toffoli_count = total_butterflies * per_butterfly_toffoli
        t_count = TOFFOLI_T_COUNT * toffoli_count
        t_depth = TOFFOLI_T_DEPTH * toffoli_count
        cnot_count = 2 * toffoli_count
        depth = 4 * toffoli_count
        ancilla_qubits = 4 * m + 5
        logical_qubits = params.n * m + ancilla_qubits
        return ResourceEstimate.from_gate_counts(
            primitive="QuantumNTT_FIPS203",
            algorithm=f"n={params.n},q={params.q}",
            logical_qubits=logical_qubits,
            toffoli_count=toffoli_count,
            t_count=t_count,
            t_depth=t_depth,
            cnot_count=cnot_count,
            ancilla_qubits=ancilla_qubits,
            depth=depth,
            notes=(
                f"FIPS 203 s4.3 7-layer ({total_butterflies} butterflies, m={m}, R=2^16 TODO); "
                "unancilla Toffoli=7T/T-depth 3; sequential t_depth. "
                "Ref: Jang et al. 2023, Appl. Sci. 13(3), 1637."
            ),
        )

    layers = params.n.bit_length() - 1
    total_butterflies = (params.n // 2) * layers

    mod_add_toffoli = 2 * m * m + 2 * m
    mod_sub_toffoli = 2 * m * m + 2 * m
    two_montgomery_toffoli = 2 * (2 * m * m + 3 * m)
    twiddle_mul_toffoli = 2 * m * m + 2 * m
    per_butterfly_toffoli = (
        mod_add_toffoli + mod_sub_toffoli + two_montgomery_toffoli + twiddle_mul_toffoli
    )

    toffoli_count = total_butterflies * per_butterfly_toffoli
    t_count = TOFFOLI_T_COUNT * toffoli_count
    t_depth = TOFFOLI_T_DEPTH * toffoli_count
    cnot_count = 2 * toffoli_count
    depth = 4 * toffoli_count
    ancilla_qubits = 4 * m + 5
    logical_qubits = params.n * m + ancilla_qubits

    return ResourceEstimate.from_gate_counts(
        primitive="QuantumNTT",
        algorithm=f"n={params.n},q={params.q}",
        logical_qubits=logical_qubits,
        toffoli_count=toffoli_count,
        t_count=t_count,
        t_depth=t_depth,
        cnot_count=cnot_count,
        ancilla_qubits=ancilla_qubits,
        depth=depth,
        notes=(
            f"Full radix-2 ({total_butterflies} butterflies, m={m}); "
            "unancilla Toffoli=7T/T-depth 3; "
            "t_depth is sequential upper bound. Ref: Jang et al. 2023, Appl. Sci. 13(3), 1637."
        ),
    )


# Re-export QuantumNTT so quickstart `from qiskit_pqc_resources.estimator import QuantumNTT` works.
from qiskit_pqc_resources.ntt import QuantumNTT  # noqa: E402

__all__ = [
    "MAGIC_FACTORY_OVERHEAD",
    "NIST_MAXDEPTH",
    "QuantumNTT",
    "ResourceEstimate",
    "estimate_ntt_resources",
]
