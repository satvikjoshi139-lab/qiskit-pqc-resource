"""Reversible Cooley-Tukey butterfly and toy NTT circuit builder.

Framework-agnostic core: does NOT import Qiskit.

Ordering convention (Phase 3, v0.1.0):
    Standard radix-2 decimation-in-time (DIT) Cooley-Tukey NTT matching
    ``classical.ntt_classical`` (bit-reversed input order).

    TODO: FIPS 203 §4.3 specifies a bit-reversed / zeta-indexed incomplete
    7-layer NTT for ML-KEM (n=256, q=3329). ML-KEM-specific ordering is
    deferred to v0.2.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from qiskit_pqc_resources.classical import _bit_reverse, _primitive_nth_root
from qiskit_pqc_resources.modular import GateOp, cdkm_add, cdkm_sub
from qiskit_pqc_resources.params import NTTParams

if TYPE_CHECKING:
    import qiskit

    from qiskit_pqc_resources.estimator import ResourceEstimate


def _effective_width(q: int, bit_width: int = 4) -> int:
    """Return arithmetic register width ``m = max(bit_width, q.bit_length())``."""
    return max(bit_width, q.bit_length())


def _inverse_ops(ops: list[GateOp]) -> list[GateOp]:
    """Return exact inverse of a self-inverse-gate sequence (x, cx, ccx)."""
    return list(reversed(ops))


def _load_constant(value: int, reg: list[int], control: int | None = None) -> list[GateOp]:
    """XOR classical ``value`` into ``reg`` (optionally controlled on ``control``)."""
    ops: list[GateOp] = []
    for i, qbit in enumerate(reg):
        if (value >> i) & 1:
            if control is None:
                ops.append(("x", (qbit,)))
            else:
                ops.append(("cx", (control, qbit)))
    return ops


def build_mod_add_out_of_place(
    u_reg: list[int],
    v_reg: list[int],
    out_ext: list[int],
    q: int,
    q_reg: list[int],
    cin: int,
    flag: int,
    pad: int,
) -> list[GateOp]:
    """Out-of-place modular adder: ``(u, v, 0) -> (u, v, (u + v) mod q)``.

    All registers must be pairwise disjoint. Assumes ``0 <= u, v < q < 2^m``
    where ``m = len(u_reg) == len(v_reg) == len(q_reg)`` and ``len(out_ext) == m + 1``.
    All ancillas (``q_reg``, ``cin``, ``flag``, ``pad``) and ``out_ext[m]`` start
    and end in ``|0>``.
    """
    m = len(u_reg)
    if len(v_reg) != m or len(q_reg) != m or len(out_ext) != m + 1:
        raise ValueError(
            f"Expected u/v/q_reg len {m} and out_ext len {m + 1}, got "
            f"{len(u_reg)}/{len(v_reg)}/{len(q_reg)}/{len(out_ext)}"
        )
    if q <= 0 or q >= (1 << m):
        raise ValueError(f"Modulus q={q} must satisfy 0 < q < 2^{m}")

    u_ext = u_reg + [pad]
    v_ext = v_reg + [pad]
    q_ext = q_reg + [pad]

    ops: list[GateOp] = []
    # 1. out_ext <- u
    for i in range(m):
        ops.append(("cx", (u_reg[i], out_ext[i])))
    # 2. out_ext <- u + v (never overflows m+1 bits since u + v < 2q < 2^(m+1))
    ops.extend(cdkm_add(v_ext, out_ext, cin))
    # 3. Subtract q and record borrow: flag = 1 iff u + v < q
    ops.extend(_load_constant(q, q_reg))
    ops.extend(cdkm_sub(q_ext, out_ext, cin, borrow=flag))
    # 4. Conditionally add q back when flag == 1 (u + v < q)
    ops.extend(_load_constant(q, q_reg))  # clear q_reg
    ops.extend(_load_constant(q, q_reg, control=flag))
    ops.extend(cdkm_add(q_ext, out_ext, cin))
    ops.extend(_load_constant(q, q_reg, control=flag))  # restore q_reg to |0>
    # 5. Uncompute flag using preserved u:
    #    out < u iff u + v >= q (i.e. flag == 0), so borrow(out - u) ^ 1 == flag
    ops.extend(cdkm_sub(u_ext, out_ext, cin, borrow=flag))
    ops.append(("x", (flag,)))
    ops.extend(cdkm_add(u_ext, out_ext, cin))
    return ops


def build_mod_sub_out_of_place(
    u_reg: list[int],
    v_reg: list[int],
    out_ext: list[int],
    q: int,
    q_reg: list[int],
    cin: int,
    flag: int,
    pad: int,
) -> list[GateOp]:
    """Out-of-place modular subtractor: ``(u, v, 0) -> (u, v, (u - v) mod q)``.

    All registers must be pairwise disjoint. Assumes ``0 <= u, v < q < 2^m``
    where ``m = len(u_reg) == len(v_reg) == len(q_reg)`` and ``len(out_ext) == m + 1``.
    All ancillas (``q_reg``, ``cin``, ``flag``, ``pad``) and ``out_ext[m]`` start
    and end in ``|0>``.
    """
    m = len(u_reg)
    if len(v_reg) != m or len(q_reg) != m or len(out_ext) != m + 1:
        raise ValueError(
            f"Expected u/v/q_reg len {m} and out_ext len {m + 1}, got "
            f"{len(u_reg)}/{len(v_reg)}/{len(q_reg)}/{len(out_ext)}"
        )
    if q <= 0 or q >= (1 << m):
        raise ValueError(f"Modulus q={q} must satisfy 0 < q < 2^{m}")

    v_ext = v_reg + [pad]
    q_ext = q_reg + [pad]

    ops: list[GateOp] = []
    # 1. out_ext <- u
    for i in range(m):
        ops.append(("cx", (u_reg[i], out_ext[i])))
    # 2. out_ext <- u - v; flag = 1 iff u < v
    ops.extend(cdkm_sub(v_ext, out_ext, cin, borrow=flag))
    # 3. Conditionally add q when flag == 1 (u < v)
    ops.extend(_load_constant(q, q_reg, control=flag))
    ops.extend(cdkm_add(q_ext, out_ext, cin))
    ops.extend(_load_constant(q, q_reg, control=flag))  # restore q_reg to |0>
    # 4. Uncompute flag using preserved v:
    #    out + v = u (< q) when flag == 0; out + v = u + q (>= q) when flag == 1.
    #    So borrow((out + v) - q) ^ 1 == flag in both cases.
    ops.extend(cdkm_add(v_ext, out_ext, cin))
    ops.extend(_load_constant(q, q_reg))
    ops.extend(cdkm_sub(q_ext, out_ext, cin, borrow=flag))
    ops.append(("x", (flag,)))
    ops.extend(cdkm_add(q_ext, out_ext, cin))
    ops.extend(_load_constant(q, q_reg))  # restore q_reg to |0>
    ops.extend(cdkm_sub(v_ext, out_ext, cin))
    return ops


def butterfly_layout(m: int) -> dict[str, object]:
    """Return qubit register indices and total qubit count for a single butterfly.

    Total qubits = ``5*m + 5``:
        - ``m=3, q=5``  -> 20 qubits
        - ``m=4, q=11`` -> 25 qubits
        - ``m=5, q=17`` -> 30 qubits
    """
    u_reg = list(range(0, m))
    v_reg = list(range(m, 2 * m))
    sum_reg = list(range(2 * m, 3 * m + 1))
    diff_reg = list(range(3 * m + 1, 4 * m + 2))
    q_reg = list(range(4 * m + 2, 5 * m + 2))
    cin = 5 * m + 2
    flag = 5 * m + 3
    pad = 5 * m + 4
    ancillas = q_reg + [cin, flag, pad, sum_reg[m], diff_reg[m]]
    return {
        "m": m,
        "u_reg": u_reg,
        "v_reg": v_reg,
        "sum_reg": sum_reg,
        "diff_reg": diff_reg,
        "q_reg": q_reg,
        "cin": cin,
        "flag": flag,
        "pad": pad,
        "ancillas": ancillas,
        "num_qubits": 5 * m + 5,
    }


def build_butterfly(
    u_reg: list[int],
    v_reg: list[int],
    sum_ext: list[int],
    diff_ext: list[int],
    q: int,
    q_reg: list[int],
    cin: int,
    flag: int,
    pad: int,
) -> list[GateOp]:
    """Build ``w=1`` modular butterfly: ``sum <- (u + v) mod q``, ``diff <- (u - v) mod q``.

    Preserves ``u_reg`` and ``v_reg`` and uncomputes all ancillas back to ``|0>``.
    """
    ops: list[GateOp] = []
    ops.extend(build_mod_add_out_of_place(u_reg, v_reg, sum_ext, q, q_reg, cin, flag, pad))
    ops.extend(build_mod_sub_out_of_place(u_reg, v_reg, diff_ext, q, q_reg, cin, flag, pad))
    return ops


@dataclass(frozen=True)
class ToyButterfly:
    """Single toy-scale ``w=1`` modular butterfly."""

    q: int
    m: int | None = None

    @property
    def width(self) -> int:
        return self.q.bit_length() if self.m is None else self.m

    def layout(self) -> dict[str, object]:
        return butterfly_layout(self.width)

    @property
    def num_qubits(self) -> int:
        return 5 * self.width + 5

    def build_gate_level(self) -> list[GateOp]:
        lay = self.layout()
        return build_butterfly(
            u_reg=lay["u_reg"],  # type: ignore[arg-type]
            v_reg=lay["v_reg"],  # type: ignore[arg-type]
            sum_ext=lay["sum_reg"],  # type: ignore[arg-type]
            diff_ext=lay["diff_reg"],  # type: ignore[arg-type]
            q=self.q,
            q_reg=lay["q_reg"],  # type: ignore[arg-type]
            cin=lay["cin"],  # type: ignore[arg-type]
            flag=lay["flag"],  # type: ignore[arg-type]
            pad=lay["pad"],  # type: ignore[arg-type]
        )


def ntt_layout(n: int, m: int) -> dict[str, object]:
    """Return qubit register indices and total qubit count for toy ``n=4`` NTT.

    Uses DESIGN B (out-of-place banks with shared scratch and twiddle registers):
        - 3 polynomial banks (``in``, ``s1``, ``out``): ``3 * n * m``
        - ``tmp_reg``, ``tw_reg``, ``tw2_reg`` (for constant-twiddle ``4v mod q``): ``3 * m``
        - ``q_reg``: ``m``
        - ``ov_sum``, ``ov_diff``, ``cin``, ``flag``, ``pad``: ``5``
        Total for ``n=4`` = ``16*m + 5`` (85 qubits for ``m=5, q=17``).
    """
    if n != 4:
        raise ValueError(f"Toy gate-level NTT layout currently supports n=4 only, got n={n}")
    idx = 0

    def alloc(k: int) -> list[int]:
        nonlocal idx
        regs = list(range(idx, idx + k))
        idx += k
        return regs

    in_regs = [alloc(m) for _ in range(n)]
    s1_regs = [alloc(m) for _ in range(n)]
    out_regs = [alloc(m) for _ in range(n)]
    tmp_reg = alloc(m)
    tw_reg = alloc(m)
    tw2_reg = alloc(m)
    q_reg = alloc(m)
    ov_sum = alloc(1)[0]
    ov_diff = alloc(1)[0]
    cin = alloc(1)[0]
    flag = alloc(1)[0]
    pad = alloc(1)[0]

    ancillas = (
        [q for r in s1_regs for q in r]
        + tmp_reg
        + tw_reg
        + tw2_reg
        + q_reg
        + [ov_sum, ov_diff, cin, flag, pad]
    )
    return {
        "n": n,
        "m": m,
        "in_regs": in_regs,
        "s1_regs": s1_regs,
        "out_regs": out_regs,
        "tmp_reg": tmp_reg,
        "tw_reg": tw_reg,
        "tw2_reg": tw2_reg,
        "q_reg": q_reg,
        "ov_sum": ov_sum,
        "ov_diff": ov_diff,
        "cin": cin,
        "flag": flag,
        "pad": pad,
        "ancillas": ancillas,
        "pure_ancillas": tmp_reg + tw_reg + tw2_reg + q_reg + [ov_sum, ov_diff, cin, flag, pad],
        "num_qubits": idx,
    }


def _build_twiddle_13_butterfly(
    u_reg: list[int],
    v_reg: list[int],
    sum_out: list[int],
    diff_out: list[int],
    q: int,
    tmp_reg: list[int],
    tw_reg: list[int],
    tw2_reg: list[int],
    q_reg: list[int],
    ov_sum: int,
    ov_diff: int,
    cin: int,
    flag: int,
    pad: int,
) -> list[GateOp]:
    """Butterfly with constant twiddle ``w = 13 ≡ -4 (mod 17)``.

    Computes:
        - ``sum_out  <- (u + 13*v) mod 17 = (u - 4*v) mod 17``
        - ``diff_out <- (u - 13*v) mod 17 = (u + 4*v) mod 17``
    All temporary registers (``tmp_reg``, ``tw_reg``, ``tw2_reg``, ``q_reg``)
    and flags return to ``|0>`` with zero register aliasing.
    """
    m = len(v_reg)
    compute_tw: list[GateOp] = []
    # tmp = v; tw = (v + tmp) mod q = 2v mod q; clear tmp
    for i in range(m):
        compute_tw.append(("cx", (v_reg[i], tmp_reg[i])))
    compute_tw.extend(
        build_mod_add_out_of_place(v_reg, tmp_reg, tw_reg + [ov_sum], q, q_reg, cin, flag, pad)
    )
    for i in range(m):
        compute_tw.append(("cx", (v_reg[i], tmp_reg[i])))
    # tmp = 2v; tw2 = (tw + tmp) mod q = 4v mod q; clear tmp
    for i in range(m):
        compute_tw.append(("cx", (tw_reg[i], tmp_reg[i])))
    compute_tw.extend(
        build_mod_add_out_of_place(tw_reg, tmp_reg, tw2_reg + [ov_sum], q, q_reg, cin, flag, pad)
    )
    for i in range(m):
        compute_tw.append(("cx", (tw_reg[i], tmp_reg[i])))

    ops: list[GateOp] = []
    ops.extend(compute_tw)
    # sum_out  <- (u - 4v) mod q = (u + 13v) mod q
    ops.extend(
        build_mod_sub_out_of_place(u_reg, tw2_reg, sum_out + [ov_sum], q, q_reg, cin, flag, pad)
    )
    # diff_out <- (u + 4v) mod q = (u - 13v) mod q
    ops.extend(
        build_mod_add_out_of_place(u_reg, tw2_reg, diff_out + [ov_diff], q, q_reg, cin, flag, pad)
    )
    # Uncompute tw2, tw, tmp back to |0>
    ops.extend(_inverse_ops(compute_tw))
    return ops


class QuantumNTT:
    """Quantum Number Theoretic Transform circuit builder and estimator."""

    def __init__(self, params: NTTParams) -> None:
        self.params = params

    @property
    def register_width(self) -> int:
        return _effective_width(self.params.q, self.params.bit_width)

    def layout(self) -> dict[str, object]:
        return ntt_layout(self.params.n, self.register_width)

    def num_qubits(self) -> int:
        """Return total qubit count required by the toy gate-level NTT circuit."""
        val = self.layout()["num_qubits"]
        if not isinstance(val, int):
            raise TypeError(f"Expected int for num_qubits, got {type(val).__name__}")
        return val

    def build_gate_level(self) -> list[GateOp]:
        """Build gate-level constant-twiddle DIT Cooley-Tukey NTT for ``n=4, q=17``.

        Input polynomial coefficients are read from ``in_regs`` in standard order;
        bit-reversal permutation ``[x0, x2, x1, x3]`` is applied via register
        indexing into stage 1 so output ``out_regs`` matches
        ``classical.ntt_classical(poly, params)`` directly.
        """
        if self.params.n != 4 or self.params.q != 17:
            raise NotImplementedError(
                f"Toy gate-level constant-twiddle NTT currently supports n=4, q=17 "
                f"(got n={self.params.n}, q={self.params.q})."
            )
        w = _primitive_nth_root(self.params.n, self.params.q)
        if w != 13:
            raise ValueError(f"Expected primitive 4th root 13 mod 17, got {w}")

        lay = self.layout()
        in_regs: list[list[int]] = lay["in_regs"]  # type: ignore[assignment]
        s1_regs: list[list[int]] = lay["s1_regs"]  # type: ignore[assignment]
        out_regs: list[list[int]] = lay["out_regs"]  # type: ignore[assignment]
        tmp_reg: list[int] = lay["tmp_reg"]  # type: ignore[assignment]
        tw_reg: list[int] = lay["tw_reg"]  # type: ignore[assignment]
        tw2_reg: list[int] = lay["tw2_reg"]  # type: ignore[assignment]
        q_reg: list[int] = lay["q_reg"]  # type: ignore[assignment]
        ov_sum: int = lay["ov_sum"]  # type: ignore[assignment]
        ov_diff: int = lay["ov_diff"]  # type: ignore[assignment]
        cin: int = lay["cin"]  # type: ignore[assignment]
        flag: int = lay["flag"]  # type: ignore[assignment]
        pad: int = lay["pad"]  # type: ignore[assignment]

        # Bit-reversed input view: [in[0], in[2], in[1], in[3]]
        a = [in_regs[_bit_reverse(i, 2)] for i in range(4)]

        ops: list[GateOp] = []
        # Stage 1: (a[0], a[1]) and (a[2], a[3]) with w = 1
        ops.extend(
            build_butterfly(
                a[0], a[1], s1_regs[0] + [ov_sum], s1_regs[1] + [ov_diff],
                self.params.q, q_reg, cin, flag, pad,
            )
        )
        ops.extend(
            build_butterfly(
                a[2], a[3], s1_regs[2] + [ov_sum], s1_regs[3] + [ov_diff],
                self.params.q, q_reg, cin, flag, pad,
            )
        )
        # Stage 2: (s1[0], s1[2]) with w = 1
        ops.extend(
            build_butterfly(
                s1_regs[0], s1_regs[2], out_regs[0] + [ov_sum], out_regs[2] + [ov_diff],
                self.params.q, q_reg, cin, flag, pad,
            )
        )
        # Stage 2: (s1[1], s1[3]) with w = 13 ≡ -4 (mod 17)
        ops.extend(
            _build_twiddle_13_butterfly(
                s1_regs[1], s1_regs[3], out_regs[1], out_regs[3],
                self.params.q, tmp_reg, tw_reg, tw2_reg, q_reg,
                ov_sum, ov_diff, cin, flag, pad,
            )
        )
        return ops

    def to_qiskit(self, *, measure: bool = False) -> qiskit.QuantumCircuit:
        """Convert this NTT circuit to a ``qiskit.QuantumCircuit``."""
        from qiskit_pqc_resources.qiskit_adapter import to_qiskit

        ops = self.build_gate_level()
        return to_qiskit(ops, self.num_qubits(), measure=measure, name="quantum_ntt")

    def estimate_resources(self, *, parallel_t_depth: bool = False) -> ResourceEstimate:
        """Return closed-form symbolic resource estimate for this NTT instance."""
        from qiskit_pqc_resources.estimator import estimate_ntt_resources

        return estimate_ntt_resources(self.params, parallel_t_depth=parallel_t_depth)
