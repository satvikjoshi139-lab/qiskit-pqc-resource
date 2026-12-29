# Qiskit Ecosystem Submission Draft (`qiskit-community/ecosystem`)

> Draft only — do NOT submit automatically. Paste into the Qiskit Ecosystem
> submission issue once repo URL, docs URL, and Zenodo DOI are finalized.

## Project Name

`qiskit-pqc-resource`

## Category

Tooling

## Description

`qiskit-pqc-resource` provides fast, closed-form quantum resource estimation
and a thin Qiskit circuit adapter for post-quantum cryptography Number
Theoretic Transform (NTT) and modular arithmetic primitives targeting ML-KEM
(FIPS 203, `n=256, q=3329`) and ML-DSA (FIPS 204, `n=256, q=8380417`). The
core estimator and classical references are framework-agnostic (pure Python
and NumPy, zero Qiskit imports), computing logical qubits, Toffoli count,
T-count, T-depth, CNOT count, ancilla qubits, depth, and NIST MAXDEPTH
feasibility in milliseconds. A thin Qiskit adapter (`qiskit_adapter.py`)
converts toy-scale reversible circuits into `qiskit.QuantumCircuit` objects
and verifies ancilla uncomputation and truth-table equivalence via
`qiskit.quantum_info.Statevector`.

## Links

- **Repository:** `https://github.com/satvikjoshi139-lab/qiskit-pqc-resource`
- **README:** `https://github.com/satvikjoshi139-lab/qiskit-pqc-resource#readme`
- **Documentation:** `https://github.com/satvikjoshi139-lab/qiskit-pqc-resource#readme` *(Sphinx docs placeholder)*

## How It Builds on Qiskit

- Declares `qiskit>=2.0` in `[project.dependencies]` in `pyproject.toml`.
- Isolates all Qiskit imports to `qiskit_pqc_resources/qiskit_adapter.py`,
  which implements `to_qiskit()` returning a real `qiskit.QuantumCircuit`
  (with optional `measure=True` classical registers) and
  `simulate_statevector()` wrapping `qiskit.quantum_info.Statevector`.
- Verified in `tests/test_qiskit_adapter.py`:
  - `test_to_qiskit_returns_quantum_circuit` asserts `QuantumNTT.to_qiskit()`
    returns a `qiskit.QuantumCircuit` with exact qubit count.
  - `test_single_butterfly_statevector_m3_q5_subset_and_basis_exhaustive`
    runs Qiskit `Statevector` on `(0, 0)` and `(2, 3)` (`m=3, q=5`, 20 qubits)
    and checks all 25 pairs via exact basis simulation.
  - `test_dirty_ancilla_raises_readable_value_error` proves dirty ancillas
    fail loudly with basis-state diagnostics.

## License Confirmation

Apache-2.0 (`LICENSE` included at repository root, OSI-approved).

## Maintainer Statement

I am the sole maintainer (Satvik Joshi) with an active commit cadence
supporting v0.1.x stabilization, Sphinx documentation, and Qiskit Ecosystem
review feedback.

## Known Approximations & Open TODOs

1. **Per-butterfly closed-form constants (`estimator.py`, `modular.py`):**
   Uses generic `m`-bit upper bounds (`10*m^2 + 12*m` Toffolis per butterfly;
   `2*m^2 + 3*m` for Montgomery; `2*m^2 + 4*m` for Barrett) citing Jang et al.
   2023, Appl. Sci. 13(3), 1637. Exact Table 2/3 constants and fixed-`R=2^16`
   ML-KEM-specific savings are marked `TODO`.
2. **Sequential T-depth upper bound (`estimator.py`, `modular.py`):**
   Reports `t_depth = 3 * toffoli_count` (unancilla Toffoli = 7 T gates,
   T-depth 3; Amy et al. 2013 / Selinger 2013). Parallel layer scheduling is
   marked `TODO`.
3. **Magic-state factory overhead (`estimator.py`):**
   `MAGIC_FACTORY_OVERHEAD = 10` is a placeholder constant (`TODO`: configurable
   surface-code distance / factory layout).
4. **NTT ordering (`ntt.py`, `classical.py`, `estimator.py`):**
   Full radix-2 DIT Cooley-Tukey (`128 * 8 = 1024` butterflies for `n=256`).
   FIPS 203 §4.3 bit-reversed / zeta-indexed incomplete 7-layer NTT (896
   butterflies) is deferred to v0.2.
5. **Toy gate-level Montgomery/Barrett (`modular.py`):**
   `build_gate_level()` raises `NotImplementedError` in v0.1.0; only
   `estimate()` is implemented for Montgomery/Barrett while toy circuits use
   verified Cuccaro CDKM `cdkm_add` / `cdkm_sub`.
6. **Bench stubs (`bench/cross_sdk_table.py`):**
   `GF(2^m)` multiplier and `Keccak-f[1600]` rows are documented stubs pending
   exact Karatsuba/Mastrovito and Chi/Theta depth formulas.
