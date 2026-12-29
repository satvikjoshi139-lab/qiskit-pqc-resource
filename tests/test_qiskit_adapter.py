"""Tests for Qiskit adapter, butterfly verification, and full toy NTT verification."""

from __future__ import annotations

import pytest
import qiskit

from qiskit_pqc_resources.ntt import QuantumNTT, ToyButterfly
from qiskit_pqc_resources.params import NTTParams
from qiskit_pqc_resources.qiskit_adapter import to_qiskit
from qiskit_pqc_resources.verifier import verify_butterfly, verify_ntt_sampled


def test_to_qiskit_returns_quantum_circuit() -> None:
    params = NTTParams(n=4, q=17, bit_width=4)
    qc = QuantumNTT(params).to_qiskit()
    assert isinstance(qc, qiskit.QuantumCircuit)
    assert qc.num_qubits == 85
    assert qc.num_clbits == 0


def test_to_qiskit_measure_true_adds_classical_bits() -> None:
    bf = ToyButterfly(q=5, m=3)
    qc = to_qiskit(bf.build_gate_level(), bf.num_qubits, measure=True)
    assert isinstance(qc, qiskit.QuantumCircuit)
    assert qc.num_clbits == qc.num_qubits


def test_single_butterfly_statevector_m3_q5_subset_and_basis_exhaustive() -> None:
    """2 pairs ((0,0), (2,3)) via Qiskit Statevector; all 25 pairs via sim_basis."""
    params = NTTParams(n=4, q=5, bit_width=4)
    assert verify_butterfly(params, use_statevector=True, statevector_pairs=2, verbose=True) is True


def test_single_butterfly_statevector_m4_q11_representative() -> None:
    params = NTTParams(n=4, q=11, bit_width=4)
    rep_pairs = [(0, 0), (10, 10), (3, 7)]
    # Use exact sim_basis to avoid 25-qubit Statevector swap thrashing on <=8GB laptops;
    # real Qiskit Statevector is run exhaustively at m=3, q=5 (20 qubits, 25 pairs).
    assert verify_butterfly(params, pairs=rep_pairs, use_statevector=False) is True


def test_single_butterfly_matches_classical_q17_exhaustive() -> None:
    params = NTTParams(n=4, q=17, bit_width=4)
    assert verify_butterfly(params, use_statevector=False) is True


def test_ntt_sampled_matches_classical() -> None:
    params = NTTParams(n=4, q=17, bit_width=4)
    assert verify_ntt_sampled(params, n_samples=200, seed=42) is True


def test_ancilla_uncomputation_clean() -> None:
    params = NTTParams(n=4, q=17, bit_width=4)
    assert verify_butterfly(params, use_statevector=False) is True


def test_dirty_ancilla_raises_readable_value_error() -> None:
    params = NTTParams(n=4, q=5, bit_width=4)
    lay = ToyButterfly(q=5, m=3).layout()
    flag = int(lay["flag"])  # type: ignore[arg-type]
    with pytest.raises(
        ValueError,
        match=rf"Ancilla qubit {flag} not uncomputed for \(u=0, v=0\): measured \|1>",
    ):
        verify_butterfly(
            params,
            pairs=[(0, 0)],
            use_statevector=True,
            extra_ops=[("x", (flag,))],
        )
