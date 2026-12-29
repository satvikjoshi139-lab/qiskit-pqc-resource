"""Tests for Keccak-f symbolic estimator and toy Keccak-f[25] circuit (v0.2.0)."""

from __future__ import annotations

import time

import qiskit

from qiskit_pqc_resources.estimator import ResourceEstimate
from qiskit_pqc_resources.keccak import KECCAK_F25_TOTAL_QUBITS, KeccakF


def test_keccak_f1600_estimate_runs_under_1s() -> None:
    t0 = time.perf_counter()
    est = KeccakF.estimate_resources(width_bits=1600, rounds=24)
    elapsed = time.perf_counter() - t0
    assert isinstance(est, ResourceEstimate)
    assert elapsed < 1.0


def test_keccak_f1600_plausible_values() -> None:
    est = KeccakF.estimate_resources(width_bits=1600, rounds=24)
    assert est.primitive == "KeccakF"
    assert est.logical_qubits == 1610
    assert est.ancilla_qubits == 10
    assert est.toffoli_count == 38_400
    assert est.t_count == 7 * est.toffoli_count
    assert est.t_depth == 3 * est.toffoli_count
    assert est.cnot_count > 0
    assert est.depth > 0
    assert isinstance(est.nist_maxdepth_ok, bool)
    assert est.nist_maxdepth_ok is True


def test_keccak_f25_estimate() -> None:
    est = KeccakF.estimate_resources(width_bits=25, rounds=12)
    assert est.primitive == "KeccakF"
    assert est.logical_qubits == 35
    assert est.ancilla_qubits == 10
    assert est.toffoli_count == 300
    assert est.t_count == 7 * est.toffoli_count
    assert est.t_depth == 3 * est.toffoli_count


def test_keccak_f25_gate_level_nonempty() -> None:
    ops = KeccakF.build_toy_keccak_f25_gate_level(rounds=12)
    assert len(ops) > 0
    valid_gates = {"x", "cx", "ccx"}
    for gate, qubits in ops:
        assert gate in valid_gates
        assert all(0 <= q < KECCAK_F25_TOTAL_QUBITS for q in qubits)


def test_keccak_f25_to_qiskit_returns_quantum_circuit() -> None:
    qc = KeccakF.to_qiskit(rounds=12)
    assert isinstance(qc, qiskit.QuantumCircuit)
    assert qc.num_qubits == 35
    assert qc.num_clbits == 0


def test_keccak_f25_verify_passes() -> None:
    assert KeccakF.verify(rounds=12) is True
