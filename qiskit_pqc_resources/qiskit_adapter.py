"""Thin Qiskit adapter layer.

This is the ONLY module in ``qiskit_pqc_resources`` that imports ``qiskit``.
All core arithmetic, NTT, and estimation modules remain framework-agnostic.
"""

from __future__ import annotations

import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector

from qiskit_pqc_resources.modular import GateOp


def to_qiskit(
    circuit_ops: list[GateOp],
    num_qubits: int,
    *,
    measure: bool = False,
    name: str = "qiskit_pqc",
) -> QuantumCircuit:
    """Convert a gate-level ``(gate, qubits)`` list into a ``qiskit.QuantumCircuit``.

    Args:
        circuit_ops: List of ``("x" | "cx" | "ccx", (q0, ...))`` tuples.
        num_qubits: Total number of qubits to allocate.
        measure: If ``False`` (default), returns an unmeasured circuit for
            composability and ``Statevector`` simulation. If ``True``, allocates
            ``num_qubits`` classical bits and measures qubit ``i`` into bit ``i``.
        name: Circuit name label.
    """
    qc = (
        QuantumCircuit(num_qubits, num_qubits, name=name)
        if measure
        else QuantumCircuit(num_qubits, name=name)
    )
    for gate, qubits in circuit_ops:
        if gate == "x":
            (t,) = qubits
            qc.x(t)
        elif gate == "cx":
            c, t = qubits
            qc.cx(c, t)
        elif gate == "ccx":
            c1, c2, t = qubits
            qc.ccx(c1, c2, t)
        else:
            raise ValueError(f"Unsupported gate in Qiskit adapter: {gate}")
    if measure:
        for i in range(num_qubits):
            qc.measure(i, i)
    return qc


def to_qiskit_with_measurements(
    circuit_ops: list[GateOp],
    num_qubits: int,
    measure_qubits: list[int],
    *,
    name: str = "qiskit_pqc_measured",
) -> QuantumCircuit:
    """Convert gate list to a ``QuantumCircuit`` measuring only ``measure_qubits``."""
    qc = QuantumCircuit(num_qubits, len(measure_qubits), name=name)
    for gate, qubits in circuit_ops:
        if gate == "x":
            (t,) = qubits
            qc.x(t)
        elif gate == "cx":
            c, t = qubits
            qc.cx(c, t)
        elif gate == "ccx":
            c1, c2, t = qubits
            qc.ccx(c1, c2, t)
        else:
            raise ValueError(f"Unsupported gate in Qiskit adapter: {gate}")
    for cidx, qidx in enumerate(measure_qubits):
        qc.measure(qidx, cidx)
    return qc


def simulate_statevector(qc: QuantumCircuit) -> np.ndarray:
    """Run deterministic ``qiskit.quantum_info.Statevector`` simulation on ``qc``."""
    sv = Statevector.from_instruction(qc)
    return np.asarray(sv.data, dtype=np.complex128)
