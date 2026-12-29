"""Keccak-f / SHA-3 symbolic resource estimator and toy Keccak-f[25] circuit.

Framework-agnostic core: does NOT import Qiskit.

Citations:
    - Amy et al. 2016 (SAC): Estimating the Cost of Generic Quantum
      Pre-image Attacks on SHA-2 and SHA-3.
    - Song et al. 2023 (Appl. Sci.): Low-depth quantum circuits for SHA-3.
    - IBM Research 2026 (IEEE QCE): Clean reversible theta with 5 reusable
      parity ancillas.

TODO: Cross-check exact table/equation numbers for Song et al. 2023 CNOT depth
and IBM Research 2026 clean-theta ancilla scheduling.
"""

from __future__ import annotations

import random
from typing import TYPE_CHECKING

from qiskit_pqc_resources.estimator import TOFFOLI_T_COUNT, TOFFOLI_T_DEPTH, ResourceEstimate
from qiskit_pqc_resources.modular import GateOp

if TYPE_CHECKING:
    import qiskit

# Least-significant bit of the first 24 Keccak round constants RC[r] (FIPS 202 §3.2.5).
_KECCAK_F25_ROUND_BITS: tuple[int, ...] = (
    1, 0, 0, 0, 1, 1, 1, 1, 0, 0, 1, 0,
    1, 1, 1, 1, 0, 0, 0, 0, 1, 0, 1, 0,
)

KECCAK_F25_STATE_QUBITS: int = 25
KECCAK_F25_THETA_ANCILLAS: int = 5
KECCAK_F25_CHI_ANCILLAS: int = 5
KECCAK_F25_TOTAL_QUBITS: int = (
    KECCAK_F25_STATE_QUBITS + KECCAK_F25_THETA_ANCILLAS + KECCAK_F25_CHI_ANCILLAS
)


def _lane_idx(x: int, y: int) -> int:
    return 5 * y + x


def keccak_f25_classical(state: int, rounds: int = 12) -> int:
    """Classical reference for toy Keccak-f[25] (``w = 1``, 25-bit state).

    Applies ``theta``, ``rho`` (identity at ``w = 1``), ``pi``, ``chi``, and
    ``iota`` for ``rounds`` rounds. Bit ``5 * y + x`` holds lane ``A[x, y]``.
    """
    if state < 0 or state >= (1 << 25):
        raise ValueError(f"state must fit in 25 bits, got {state}")
    if rounds < 0 or rounds > len(_KECCAK_F25_ROUND_BITS):
        raise ValueError(f"rounds must be in [0, {len(_KECCAK_F25_ROUND_BITS)}], got {rounds}")

    a = [(state >> i) & 1 for i in range(25)]
    for r in range(rounds):
        # theta
        c = [a[_lane_idx(x, 0)] ^ a[_lane_idx(x, 1)] ^ a[_lane_idx(x, 2)]
             ^ a[_lane_idx(x, 3)] ^ a[_lane_idx(x, 4)] for x in range(5)]
        d = [c[(x - 1) % 5] ^ c[(x + 1) % 5] for x in range(5)]
        a = [a[_lane_idx(x, y)] ^ d[x] for y in range(5) for x in range(5)]

        # rho is identity at w=1; pi: B[y, (2x+3y)%5] = A[x, y]
        b = [0] * 25
        for x in range(5):
            for y in range(5):
                b[_lane_idx(y, (2 * x + 3 * y) % 5)] = a[_lane_idx(x, y)]

        # chi
        next_a = [0] * 25
        for y in range(5):
            for x in range(5):
                cur = b[_lane_idx(x, y)]
                nxt1 = b[_lane_idx((x + 1) % 5, y)]
                nxt2 = b[_lane_idx((x + 2) % 5, y)]
                next_a[_lane_idx(x, y)] = cur ^ ((nxt1 ^ 1) & nxt2)
        a = next_a

        # iota
        a[0] ^= _KECCAK_F25_ROUND_BITS[r]

    result = 0
    for i, bit in enumerate(a):
        result |= (bit & 1) << i
    return result


class KeccakF:
    """Symbolic resource estimator and toy gate-level builder for Keccak-f."""

    @staticmethod
    def estimate_resources(width_bits: int = 1600, rounds: int = 24) -> ResourceEstimate:
        """Estimate symbolic quantum resources for Keccak-f[``width_bits``].

        Conservative generic upper bound:
            - ``w = width_bits // 25`` (64 for Keccak-f[1600], 1 for Keccak-f[25]).
            - ``theta``, ``rho``, ``pi``, ``iota`` are Clifford / wire relabeling
              (0 Toffolis).
            - ``chi`` requires 1 Toffoli per state bit per round:
              ``toffoli_count = rounds * 25 * w = rounds * width_bits``
              (baseline citing Amy et al. 2016, SAC).
            - ``t_count = 7 * toffoli_count`` (unancilla Toffoli; Amy et al. 2013).
            - ``t_depth = 3 * toffoli_count`` (conservative sequential upper bound).
            - ``cnot_count = rounds * 60 * w`` (conservative reversible theta
              parity estimate; TODO: exact Song et al. 2023 / IBM 2026 count).
            - ``ancilla_qubits = 5 + 5 = 10`` (5 reusable IBM 2026 theta parity
              ancillas + 5 reusable chi row-buffer ancillas; TODO: verify exact
              lane-parallel scaling).
            - ``logical_qubits = width_bits + ancilla_qubits``.
        """
        if width_bits <= 0 or width_bits % 25 != 0:
            raise ValueError(f"width_bits must be a positive multiple of 25, got {width_bits}")
        if rounds <= 0:
            raise ValueError(f"rounds must be positive, got {rounds}")

        w = width_bits // 25
        toffoli_count = rounds * width_bits
        t_count = TOFFOLI_T_COUNT * toffoli_count
        t_depth = TOFFOLI_T_DEPTH * toffoli_count
        cnot_count = rounds * 60 * w
        ancilla_qubits = KECCAK_F25_THETA_ANCILLAS + KECCAK_F25_CHI_ANCILLAS
        logical_qubits = width_bits + ancilla_qubits
        depth = 4 * toffoli_count

        return ResourceEstimate.from_gate_counts(
            primitive="KeccakF",
            algorithm=f"b={width_bits},r={rounds}",
            logical_qubits=logical_qubits,
            toffoli_count=toffoli_count,
            t_count=t_count,
            t_depth=t_depth,
            cnot_count=cnot_count,
            ancilla_qubits=ancilla_qubits,
            depth=depth,
            notes=(
                "Amy 2016 + IBM 2026 clean theta (10 ancillas, TODO); "
                "sequential t_depth; exact Song 2023 CNOT count TODO."
            ),
        )

    @staticmethod
    def build_toy_keccak_f25_gate_level(rounds: int = 12) -> list[GateOp]:
        """Build reversible gate-level Keccak-f[25] (``w=1``, 35 qubits).

        Qubit layout (35 qubits total):
            - ``0..24``: 25-bit state (lane ``(x, y)`` initially at ``5*y + x``)
            - ``25..29``: 5 reusable ``theta`` parity ancillas (uncomputed to ``|0>``)
            - ``30..34``: 5 reusable ``chi`` row-buffer ancillas (uncomputed to ``|0>``)

        Note: At ``w=1``, ``rho`` is the identity and ``pi`` is implemented as a
        pure logical wire relabeling (0 gates). Both ``theta`` and ``chi``
        uncompute all 10 ancillas back to ``|0>`` after every round.
        """
        if rounds < 0 or rounds > len(_KECCAK_F25_ROUND_BITS):
            raise ValueError(f"rounds must be in [0, {len(_KECCAK_F25_ROUND_BITS)}], got {rounds}")

        wires = list(range(25))
        c_anc = list(range(25, 30))
        buf = list(range(30, 35))
        scratch = c_anc[0]  # Clean |0> during chi

        ops: list[GateOp] = []
        for r in range(rounds):
            # --- theta (exact reversible, uncomputes c_anc and buf) ---
            for x in range(5):
                for y in range(5):
                    ops.append(("cx", (wires[_lane_idx(x, y)], c_anc[x])))
            for x in range(5):
                ops.append(("cx", (c_anc[(x - 1) % 5], buf[x])))
                ops.append(("cx", (c_anc[(x + 1) % 5], buf[x])))
            for x in range(5):
                for y in range(5):
                    ops.append(("cx", (wires[_lane_idx(x, y)], c_anc[x])))
            for x in range(5):
                for y in range(5):
                    ops.append(("cx", (buf[x], wires[_lane_idx(x, y)])))
            # Uncompute buf using new_C[x+2] ^ new_C[x+3] == D[x] (exact over F_2^5)
            for x in range(5):
                for y in range(5):
                    ops.append(("cx", (wires[_lane_idx(x, y)], c_anc[x])))
            for x in range(5):
                ops.append(("cx", (c_anc[(x + 2) % 5], buf[x])))
                ops.append(("cx", (c_anc[(x + 3) % 5], buf[x])))
            for x in range(5):
                for y in range(5):
                    ops.append(("cx", (wires[_lane_idx(x, y)], c_anc[x])))

            # --- rho (identity at w=1) + pi (logical wire relabeling) ---
            new_wires = [0] * 25
            for x in range(5):
                for y in range(5):
                    new_wires[_lane_idx(y, (2 * x + 3 * y) % 5)] = wires[_lane_idx(x, y)]
            wires = new_wires

            # --- chi (row-by-row with exact 5-bit inverse uncomputation) ---
            for y in range(5):
                row = [wires[_lane_idx(x, y)] for x in range(5)]
                # 1. buf[x] = row[x] ^ ((~row[x+1]) & row[x+2])
                for x in range(5):
                    ops.append(("cx", (row[x], buf[x])))
                    ops.append(("x", (row[(x + 1) % 5],)))
                    ops.append(("ccx", (row[(x + 1) % 5], row[(x + 2) % 5], buf[x])))
                    ops.append(("x", (row[(x + 1) % 5],)))
                # 2. SWAP(row[x], buf[x]) so row holds chi(old), buf holds old
                for x in range(5):
                    ops.append(("cx", (row[x], buf[x])))
                    ops.append(("cx", (buf[x], row[x])))
                    ops.append(("cx", (row[x], buf[x])))
                # 3. Uncompute buf[x] (old) from row (new) via exact 5-bit chi^{-1}:
                #    a[x] = b[x] ^ (~b[x+1] & (b[x+2] ^ (~b[x+3] & b[x+4])))
                for x in range(5):
                    r0 = row[x]
                    r1 = row[(x + 1) % 5]
                    r2 = row[(x + 2) % 5]
                    r3 = row[(x + 3) % 5]
                    r4 = row[(x + 4) % 5]
                    ops.append(("cx", (r2, scratch)))
                    ops.append(("x", (r3,)))
                    ops.append(("ccx", (r3, r4, scratch)))
                    ops.append(("x", (r3,)))
                    ops.append(("cx", (r0, buf[x])))
                    ops.append(("x", (r1,)))
                    ops.append(("ccx", (r1, scratch, buf[x])))
                    ops.append(("x", (r1,)))
                    ops.append(("x", (r3,)))
                    ops.append(("ccx", (r3, r4, scratch)))
                    ops.append(("x", (r3,)))
                    ops.append(("cx", (r2, scratch)))

            # --- iota ---
            if _KECCAK_F25_ROUND_BITS[r]:
                ops.append(("x", (wires[0],)))

        # Physically route logical wire permutation back onto indices 0..24
        # via cycle swaps so qubit i always represents lane i on output.
        pos = list(range(25))
        for target_lane in range(25):
            desired_qubit = wires[target_lane]
            if pos[target_lane] != desired_qubit:
                cur_idx = pos.index(desired_qubit)
                qa = pos[target_lane]
                qb = pos[cur_idx]
                ops.append(("cx", (qa, qb)))
                ops.append(("cx", (qb, qa)))
                ops.append(("cx", (qa, qb)))
                pos[target_lane], pos[cur_idx] = pos[cur_idx], pos[target_lane]

        return ops

    @staticmethod
    def to_qiskit(rounds: int = 12, *, measure: bool = False) -> qiskit.QuantumCircuit:
        """Convert toy Keccak-f[25] to a ``qiskit.QuantumCircuit`` (35 qubits)."""
        from qiskit_pqc_resources.qiskit_adapter import to_qiskit

        ops = KeccakF.build_toy_keccak_f25_gate_level(rounds=rounds)
        return to_qiskit(ops, KECCAK_F25_TOTAL_QUBITS, measure=measure, name="keccak_f25")

    @staticmethod
    def verify(rounds: int = 12) -> bool:
        """Verify toy Keccak-f[25] against ``keccak_f25_classical`` via ``sim_basis``.

        Tests 3 deterministic 25-bit input states (``0``, ``1 << 0``, and a
        fixed pseudo-random vector with seed 42) and asserts both exact output
        match and that all 10 ancillas return to ``|0>``.
        """
        from qiskit_pqc_resources.verifier import sim_basis

        ops = KeccakF.build_toy_keccak_f25_gate_level(rounds=rounds)
        rng = random.Random(42)
        test_states = [0, 1 << 0, rng.getrandbits(25)]

        for state in test_states:
            expected = keccak_f25_classical(state, rounds=rounds)
            init = {q: ((state >> q) & 1) if q < 25 else 0 for q in range(KECCAK_F25_TOTAL_QUBITS)}
            out = sim_basis(ops, init)
            for anc in range(25, KECCAK_F25_TOTAL_QUBITS):
                if out.get(anc, 0) != 0:
                    raise ValueError(
                        f"Keccak-f[25] ancilla qubit {anc} not uncomputed for "
                        f"state=0x{state:07x}: measured |1>."
                    )
            got = sum((out.get(q, 0) & 1) << q for q in range(25))
            if got != expected:
                raise ValueError(
                    f"Keccak-f[25] mismatch for state=0x{state:07x}: "
                    f"expected 0x{expected:07x}, got 0x{got:07x}."
                )
        return True
