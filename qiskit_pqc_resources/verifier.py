"""Deterministic circuit verifier (ancilla uncomputation + classical truth table).

Does not import ``qiskit`` directly; delegates ``Statevector`` simulation to
``qiskit_adapter.simulate_statevector`` so Qiskit stays isolated.
"""

from __future__ import annotations

import random
import time

import numpy as np

from qiskit_pqc_resources.classical import ntt_classical
from qiskit_pqc_resources.modular import GateOp
from qiskit_pqc_resources.ntt import QuantumNTT, ToyButterfly
from qiskit_pqc_resources.params import NTTParams
from qiskit_pqc_resources.qiskit_adapter import simulate_statevector, to_qiskit

STATEVECTOR_MAX_QUBITS: int = 20
ANCILLA_TOL: float = 1e-10


def sim_basis(
    ops: list[GateOp],
    init: dict[int, int],
) -> dict[int, int]:
    """Exact pure-Python computational-basis simulator for ``x``, ``cx``, ``ccx``."""
    state = dict(init)
    for gate, qubits in ops:
        if gate == "x":
            (t,) = qubits
            state[t] = state.get(t, 0) ^ 1
        elif gate == "cx":
            c, t = qubits
            if state.get(c, 0):
                state[t] = state.get(t, 0) ^ 1
        elif gate == "ccx":
            c1, c2, t = qubits
            if state.get(c1, 0) and state.get(c2, 0):
                state[t] = state.get(t, 0) ^ 1
        else:
            raise ValueError(f"Unsupported gate in basis simulator: {gate}")
    return state


def _encode_int(value: int, reg: list[int]) -> list[GateOp]:
    return [("x", (qbit,)) for i, qbit in enumerate(reg) if (value >> i) & 1]


def _encode_dict(value: int, reg: list[int]) -> dict[int, int]:
    return {qbit: (value >> i) & 1 for i, qbit in enumerate(reg)}


def _decode_dict(state: dict[int, int], reg: list[int]) -> int:
    return sum((state.get(qbit, 0) & 1) << i for i, qbit in enumerate(reg))


def _check_statevector_ancillas(
    sv_data: np.ndarray,
    num_qubits: int,
    ancillas: list[int],
    label: str,
) -> int:
    """Assert every ancilla qubit has ``P(|1>) <= ANCILLA_TOL`` and return peak basis index."""
    probs = np.abs(sv_data) ** 2
    peak_idx = int(np.argmax(probs))
    # Fast sparse check: inspect only amplitudes carrying non-negligible probability.
    nz = np.flatnonzero(probs > ANCILLA_TOL * 1e-2)
    nz_probs = probs[nz]
    for qbit in ancillas:
        p_one = float(np.sum(nz_probs[((nz >> qbit) & 1) == 1]))
        if p_one > ANCILLA_TOL:
            bitstring = format(peak_idx, f"0{num_qubits}b")
            raise ValueError(
                f"Ancilla qubit {qbit} not uncomputed for {label}: "
                f"measured |1> in basis state |{bitstring}> with p={p_one:.3e} "
                f"(state: 0b{bitstring})."
            )
    return peak_idx


def _decode_basis_idx(idx: int, reg: list[int]) -> int:
    return sum(((idx >> qbit) & 1) << i for i, qbit in enumerate(reg))


def verify_butterfly(
    params: NTTParams,
    *,
    pairs: list[tuple[int, int]] | None = None,
    use_statevector: bool | None = None,
    statevector_pairs: int = 2,
    extra_ops: list[GateOp] | None = None,
    verbose: bool = False,
) -> bool:
    """Verify toy ``w=1`` butterfly outputs and ancilla uncomputation.

    Checks:
        - ``sum_out == (u + v) mod q``
        - ``diff_out == (u - v) mod q``
        - ``u_reg`` and ``v_reg`` preserved
        - Every ancilla/flag/cin/pad/overflow qubit returns to ``|0>``

    Uses Qiskit ``Statevector`` on up to ``statevector_pairs`` pairs when
    ``num_qubits <= STATEVECTOR_MAX_QUBITS`` (unless overridden by
    ``use_statevector``), and exact ``sim_basis`` for all remaining pairs.
    """
    m = params.q.bit_length()
    bf = ToyButterfly(q=params.q, m=m)
    lay = bf.layout()
    u_reg: list[int] = lay["u_reg"]  # type: ignore[assignment]
    v_reg: list[int] = lay["v_reg"]  # type: ignore[assignment]
    sum_reg: list[int] = lay["sum_reg"]  # type: ignore[assignment]
    diff_reg: list[int] = lay["diff_reg"]  # type: ignore[assignment]
    ancillas: list[int] = lay["ancillas"]  # type: ignore[assignment]
    num_qubits: int = lay["num_qubits"]  # type: ignore[assignment]

    ops = bf.build_gate_level()
    if extra_ops:
        ops = ops + list(extra_ops)

    sv_mode = (num_qubits <= STATEVECTOR_MAX_QUBITS) if use_statevector is None else use_statevector
    test_pairs = (
        pairs
        if pairs is not None
        else [(u, v) for u in range(params.q) for v in range(params.q)]
    )

    # Select which pairs run via Qiskit Statevector (default: (0,0) and (2,3) when present).
    sv_set: set[tuple[int, int]] = set()
    if sv_mode and statevector_pairs > 0:
        for candidate in ((0, 0), (2, 3)):
            if candidate in test_pairs and len(sv_set) < statevector_pairs:
                sv_set.add(candidate)
        for pair in test_pairs:
            if len(sv_set) >= statevector_pairs:
                break
            sv_set.add(pair)

    # Build base unmeasured QuantumCircuit ONCE outside the loop (Statevector path).
    base_qc = to_qiskit(ops, num_qubits, measure=False, name="verify_bf_base") if sv_set else None

    for u, v in test_pairs:
        t0 = time.perf_counter()
        exp_sum = (u + v) % params.q
        exp_diff = (u - v) % params.q
        label = f"(u={u}, v={v})"
        run_sv = (u, v) in sv_set

        if run_sv:
            assert base_qc is not None
            prep = _encode_int(u, u_reg) + _encode_int(v, v_reg)
            qc = to_qiskit(prep, num_qubits, measure=False, name="verify_bf")
            qc.compose(base_qc, inplace=True)
            sv_data = simulate_statevector(qc)
            peak_idx = _check_statevector_ancillas(sv_data, num_qubits, ancillas, label)
            got_u = _decode_basis_idx(peak_idx, u_reg)
            got_v = _decode_basis_idx(peak_idx, v_reg)
            got_sum = _decode_basis_idx(peak_idx, sum_reg[:m])
            got_diff = _decode_basis_idx(peak_idx, diff_reg[:m])
        else:
            init: dict[int, int] = {q: 0 for q in range(num_qubits)}
            init.update(_encode_dict(u, u_reg))
            init.update(_encode_dict(v, v_reg))
            out = sim_basis(ops, init)
            for qbit in ancillas:
                if out.get(qbit, 0) != 0:
                    bitstring = "".join(str(out.get(k, 0)) for k in range(num_qubits - 1, -1, -1))
                    raise ValueError(
                        f"Ancilla qubit {qbit} not uncomputed for {label}: "
                        f"measured |1> in basis state |{bitstring}> with p=1.000e+00 "
                        f"(state: 0b{bitstring})."
                    )
            got_u = _decode_dict(out, u_reg)
            got_v = _decode_dict(out, v_reg)
            got_sum = _decode_dict(out, sum_reg[:m])
            got_diff = _decode_dict(out, diff_reg[:m])

        elapsed = time.perf_counter() - t0
        if verbose and run_sv:
            print(f"[verify_butterfly] q={params.q} m={m} pair=({u},{v}) elapsed={elapsed:.2f}s")

        if got_u != u or got_v != v:
            raise ValueError(
                f"Input register corrupted for {label}: got (u={got_u}, v={got_v})"
            )
        if got_sum != exp_sum or got_diff != exp_diff:
            raise ValueError(
                f"Butterfly mismatch for {label}: expected (sum={exp_sum}, diff={exp_diff}), "
                f"got (sum={got_sum}, diff={got_diff})"
            )
    return True


def verify_ntt_sampled(
    params: NTTParams,
    n_samples: int = 200,
    seed: int = 42,
) -> bool:
    """Verify full toy ``QuantumNTT`` against ``classical.ntt_classical``.

    Generates ``n_samples`` deterministic random polynomials, simulates the
    constant-twiddle circuit using exact ``sim_basis``, checks every output
    coefficient matches ``classical.ntt_classical``, and asserts all pure
    ancillas return to ``|0>``.
    """
    ntt = QuantumNTT(params)
    lay = ntt.layout()
    in_regs: list[list[int]] = lay["in_regs"]  # type: ignore[assignment]
    out_regs: list[list[int]] = lay["out_regs"]  # type: ignore[assignment]
    pure_ancillas: list[int] = lay["pure_ancillas"]  # type: ignore[assignment]
    num_qubits: int = lay["num_qubits"]  # type: ignore[assignment]
    ops = ntt.build_gate_level()

    rng = random.Random(seed)
    for sample_idx in range(n_samples):
        poly = [rng.randrange(0, params.q) for _ in range(params.n)]
        expected = ntt_classical(poly, params)

        init: dict[int, int] = {q: 0 for q in range(num_qubits)}
        for coeff, reg in zip(poly, in_regs, strict=True):
            init.update(_encode_dict(coeff, reg))
        out = sim_basis(ops, init)

        for qbit in pure_ancillas:
            if out.get(qbit, 0) != 0:
                bitstring = "".join(str(out.get(k, 0)) for k in range(num_qubits - 1, -1, -1))
                raise ValueError(
                    f"Ancilla qubit {qbit} not uncomputed for sample {sample_idx} (poly={poly}): "
                    f"measured |1> in basis state |{bitstring}> with p=1.000e+00 "
                    f"(state: 0b{bitstring})."
                )

        got = [_decode_dict(out, reg) for reg in out_regs]
        if got != expected:
            raise ValueError(
                f"NTT mismatch for sample {sample_idx} (poly={poly}): "
                f"expected {expected}, got {got}"
            )
    return True
