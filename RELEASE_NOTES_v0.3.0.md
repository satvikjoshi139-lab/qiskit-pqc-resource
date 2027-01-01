# Release Notes — `qiskit-pqc-resource` v0.3.0

Zenodo v0.3.0 DOI: 10.5281/zenodo.25860330 (concept DOI: 10.5281/zenodo.25756634)

Local feature release adding full gate-level modular arithmetic, parallelized
`O(m log n)` T-depth estimation, and optional cross-SDK benchmark hooks.

*(Not yet committed, tagged, or pushed to GitHub. v0.1.0 and v0.2.0 release
history, PyPI releases, and Zenodo DOIs are unchanged.)*

## Highlights

- **Gate-level modular arithmetic (`modular.py`)**:
  - `rev_mod_add(a_reg, b_reg, q, ancillas)`: in-place reversible
    `b <- (a + b) mod q` with clean flag uncomputation via
    `borrow(r - a) ^ 1 == flag` (`m + 4` ancillas).
  - `rev_mod_mul(a_reg, b_reg, out_reg, q, ancillas)`: schoolbook
    shift-and-add multiplier with non-aliased doubling chain
    (`m^2 + 2*m + 4` ancillas).
  - `MontgomeryReduction.build_gate_level(params)` and
    `BarrettReduction.build_gate_level(params)`: Bennett compute-copy-uncompute
    gate-level REDC (`R = 2^16` for ML-KEM, `R = 2^q.bit_length()` for toy)
    and Barrett reduction (`mu = floor(4^k / q)`), leaving all ancillas in `|0>`.
- **Parallelized T-depth (`estimator.py`, `ntt.py`)**:
  - Added `parallel_t_depth: bool = False` (Option A default preserves all 46
    existing v0.1.0/v0.2.0 tests untouched).
  - When `parallel_t_depth=True`, reports `O(m log n)` T-depth across `n/2`
    independent butterflies per NTT stage:
    - `QuantumNTT_FIPS203` (`n=256, q=3329, m=12`): `1,512` (vs sequential `2,548,224`).
    - Generic `QuantumNTT` (`n=256, q=3329, m=12`): `2,880` (vs sequential `4,866,048`).
  - Note: parallel T-depth assumes shared ancillas (`3,125` logical qubits for
    ML-KEM) and is a scheduling-model lower bound; a full space-time model with
    per-butterfly ancillas for 128 concurrent butterflies would require
    `128 × per_butterfly_ancillas` additional qubits.
- **Cross-SDK benchmark harness (`bench/cross_sdk_table.py`)**:
  - Optional `try/except ImportError` probes for Google Qualtran and Microsoft
    Azure Quantum Resource Estimator with graceful fallback message.
  - Added `qiskit-pqc-resource (Toffoli / qubits) | Qualtran | Azure | runtime_ms`
    columns.
- **Tests**:
  - Replaced 2 `NotImplementedError` tests in `tests/test_modular.py` with
    6 real gate-level verification tests (`rev_mod_add` exhaustive `m=3, q=5`
    and `m=4, q=11`; `rev_mod_mul` exhaustive `m=3, q=5` and 50-sample
    `m=4, q=11`; `MontgomeryReduction` and `BarrettReduction` gate-level
    against `classical.py` for `m=4, q=17`).
  - Added 3 tests in `tests/test_estimator.py`.
  - Added 2 tests in `tests/test_bench_cross_sdk.py`.
  - Note: `q=17` toy Montgomery/Barrett tests use `q.bit_length() == 5` bits with
    `R = 32` (`bit_width=4` is only the `NTTParams` preset field). Added
    `test_montgomery_build_gate_level_matches_classical_m12_q3329_R65536` to
    directly cover the fixed `R = 2^16 = 65536` FIPS 203 branch (with a 10s
    per-pair `pytest.skip` guard for `sim_basis`).
  - **Expected total: 59 tests**.

## Cross-SDK Benchmark Results

Real offline reference measurements added to `bench/cross_sdk_table.py`
(`bench/comparison_table.md`):

- **Qualtran `0.7.0`**: `Add(QUInt(m))` per-butterfly adder analogue via
  `get_cost_value(bloq, QECGatesCost())`, with `and_bloq` mapped as
  Toffoli-class when `toffoli` is absent/zero (probe: `Add(8)` ->
  `and_bloq=7`, `clifford=46`, `qubits=16`, `0.20 ms`).
- **Azure Quantum Resource Estimator (`qdk 1.35.0`, `qsharp 1.31.0`)**:
  uses legacy `qsharp.estimate` offline without an Azure account (probe:
  `Add8()` -> `cczCount=8`, `numQubits=24`, `tCount=0`, `3.47 ms`).
  `cczCount` is normalized as Toffoli-class. Note: the legacy
  `qsharp.estimate` API is deprecated in favor of `qdk.qre`; the benchmark
  pins `qdk 1.35.0` for reproducibility, and because NTT has no native Azure
  Q# analogue, an `m`-bit ripple-carry adder reference is reported.
- **`GF(2^m)` and `KeccakF` rows**: marked `N/A (no analogue)` honestly.

## Known Approximations & TODOs

- **Song et al. 2023 fixed-`R = 2^16` constants**: Exact Table 2/3 equation
  numbers for ML-KEM Montgomery multiply (`2m^2 + 3m` placeholder) in
  G. Song, K. Jang, S. Eum, M. Sim, and H. Seo, *Appl. Sci.* 13(18), 10373
  (2023, DOI: `10.3390/app131810373`) remain marked `TODO`.
- **Parallel T-depth scheduling**: `layers * 3 * (6 * m)` (FIPS 203) and
  `layers * 3 * (10 * m)` (generic) are `O(m log n)` scheduling-model lower
  bounds assuming shared ancillas (`3,125` logical qubits for ML-KEM). A full
  space-time model with per-butterfly ancillas for 128 concurrent butterflies
  would require `128 × per_butterfly_ancillas` additional qubits. Exact depth
  constants remain `TODO` citing Amy et al. 2013 / Song et al. 2023.
- **Qualtran / Azure comparison hooks**: Print graceful fallback when those
  optional packages are not installed; exact external-estimator bindings are
  marked `TODO`.
- **v0.3.0 release status**: v0.2.0 is live on PyPI; v0.3.0 is local and
  unreleased (pending Qiskit Ecosystem PR #1537 merge). `CITATION.cff` and
  `.zenodo.json` retain the v0.2.0 DOI until v0.3.0 is released and archived.
