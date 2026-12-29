# Release Notes — `qiskit-pqc-resource` v0.2.0

Zenodo v0.2.0 DOI: 10.5281/zenodo.25762348 (concept DOI: 10.5281/zenodo.25756634)

Minor feature release adding the exact FIPS 203 §4.3 ML-KEM NTT estimator and
the Keccak-f / SHA-3 symbolic estimator plus toy reversible `Keccak-f[25]`.

*(v0.1.0 git tag, PyPI release, and Zenodo DOI `10.5281/zenodo.25756634` are
unchanged.)*

## Highlights

- **Exact ML-KEM FIPS 203 §4.3 NTT estimator (`QuantumNTT_FIPS203`)**:
  - New `NTTParams.ml_kem_fips203()` preset (`n=256, q=3329, bit_width=12`).
  - `estimate_ntt_resources(params, exact_fips203=True)` models the
    incomplete 7-layer NTT (`128 × 7 = 896` butterflies) with 1 modular add,
    1 modular sub, and 1 Montgomery multiply (`R = 2^16` placeholder).
  - ML-KEM FIPS 203 estimate: `849,408` Toffoli (`948` / butterfly),
    `5,945,856` T-count, `2,548,224` T-depth (sequential upper bound),
    `3,125` logical qubits (`53` ancillas), `nist_maxdepth_ok=True`.
  - Existing `NTTParams.ml_kem()` generic 8-layer path (`1,622,016` Toffoli)
    remains intact for backward compatibility.
- **Keccak-f[1600] symbolic estimator & toy `Keccak-f[25]` (`keccak.py`)**:
  - Framework-agnostic (zero Qiskit imports).
  - `KeccakF.estimate_resources(width_bits=1600, rounds=24)`:
    `1,610` logical qubits (`1,600` state + `10` ancillas),
    `38,400` Toffoli, `268,800` T-count, `115,200` T-depth,
    `nist_maxdepth_ok=True`.
  - `KeccakF.build_toy_keccak_f25_gate_level(rounds=12)`: 35-qubit reversible
    circuit (`25` state + `5` reusable `theta` ancillas + `5` reusable `chi`
    row-buffer ancillas). All 10 ancillas are uncomputed back to `|0>` after
    every round using the exact `F_2^5` inverse of `theta` parity mixing and
    the exact 5-bit inverse of `chi`.
  - `KeccakF.to_qiskit()` delegates to `qiskit_adapter.to_qiskit()`.
  - `KeccakF.verify(rounds=12)` checks 3 deterministic 25-bit states
    (`0`, `1 << 0`, and fixed random seed 42) against `keccak_f25_classical()`
    for all 12 rounds via `sim_basis`.
- **Updated benchmark table**: `bench/cross_sdk_table.py` and
  `bench/comparison_table.md` now include both generic and FIPS 203 ML-KEM NTT
  rows plus the `KeccakF` symbolic estimate (replacing the v0.1.0 stub).
- **Tests**: 10 new tests added (`4` in `tests/test_estimator.py`, `6` in
  `tests/test_keccak.py`) → **46 tests expected total**.

## Known Approximations & TODOs

- **Jang et al. 2023 fixed-`R = 2^16` constants**: Exact Table 2/3 equation
  numbers for the ML-KEM Montgomery multiply (`2m^2 + 3m` placeholder) are
  marked `TODO`.
- **Sequential T-depth**: Both `QuantumNTT_FIPS203` and `KeccakF` report
  `t_depth = 3 * toffoli_count` (conservative sequential upper bound).
- **Keccak CNOT & ancilla constants**: `cnot_count = rounds * 60 * w` and
  `ancilla_qubits = 10` (`5` clean `theta` + `5` `chi` row-buffer) are
  conservative placeholders pending exact Table/Equation cross-checks against
  Amy et al. 2016 (SAC), Song et al. 2023 (Appl. Sci.), and IBM Research 2026
  (IEEE QCE).
- **FIPS 203 NTT gate-level ordering**: Full gate-level bit-reversed /
  zeta-indexed incomplete ML-KEM NTT circuit remains deferred beyond v0.2.0.
- **v0.2.0 Zenodo DOI**: `CITATION.cff` and `.zenodo.json` retain the v0.1.0
  DOI until the v0.2.0 release is archived on Zenodo.
