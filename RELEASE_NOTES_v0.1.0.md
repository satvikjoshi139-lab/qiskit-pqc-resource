# Release Notes — `qiskit-pqc-resource` v0.1.0

Initial alpha release targeting Qiskit Ecosystem submission (Tooling category).

## Highlights

- **36 tests passing** (`pytest -v`), `mypy qiskit_pqc_resources` clean across 8 source files.
- **Framework-agnostic core** (`params.py`, `classical.py`, `modular.py`, `ntt.py`, `estimator.py`) with zero Qiskit imports; all Qiskit integration is isolated in `qiskit_adapter.py` (`qiskit>=2.0` declared in `[project.dependencies]`).
- **Bit-exact classical reference** (`classical.py`) for Montgomery multiplication, Barrett reduction, and radix-2 Cooley-Tukey NTT/INTT.
- **Verified reversible primitives & toy quantum NTT**:
  - Cuccaro CDKM `cdkm_add` and true two's-complement `cdkm_sub` (exhaustively verified for `m=3` and `m=4`).
  - Out-of-place modular adder/subtractor and `w=1` butterfly verified via Qiskit `Statevector` (`m=3, q=5`: `(0,0)` and `(2,3)`, plus all 25 pairs via exact basis simulation) and `sim_basis` (`m=4, q=11` representative; `m=5, q=17` all 289 pairs).
  - Full 4-point constant-twiddle (`w=13 ≡ -4 mod 17`) DIT Cooley-Tukey `QuantumNTT` matching `classical.ntt_classical` across 200 deterministic random polynomials.
  - Ancilla uncomputation verifier with basis-state diagnostics.
- **Fast closed-form symbolic estimator** (`estimate_ntt_resources()` / `QuantumNTT.estimate_resources()`):
  - ML-KEM (`n=256, q=3329, m=12`): `1,622,016` Toffoli, `11,354,112` T, `3,125` logical qubits, `nist_maxdepth_ok=True` (<1s).
  - ML-DSA (`n=256, q=8380417, m=23`): `5,699,584` Toffoli, `39,897,088` T, `5,985` logical qubits, `nist_maxdepth_ok=True` (<1s).
- **Benchmark harness**: `bench/cross_sdk_table.py` generates `bench/comparison_table.md` comparing `QuantumNTT` with stub rows for `GF(2^m)` and `Keccak-f[1600]`.
- **Ecosystem & citation prep**: `CITATION.cff`, `.zenodo.json`, Apache-2.0 `LICENSE`, and `ECOSYSTEM_PR.md` draft.

## Known Limitations & TODOs

- Per-butterfly constants (`10*m^2 + 12*m`) and Montgomery/Barrett estimates use generic `m`-bit upper bounds citing Jang et al. 2023, Appl. Sci. 13(3), 1637; exact Table 2/3 constants and ML-KEM fixed-`R=2^16` savings are deferred.
- `t_depth = 3 * toffoli_count` is a conservative sequential upper bound (parallel layer scheduling TODO).
- `MAGIC_FACTORY_OVERHEAD = 10` is a placeholder constant.
- Full radix-2 NTT (`1024` butterflies for `n=256`) is modeled; FIPS 203 §4.3 incomplete 7-layer NTT (`896` butterflies) is deferred to v0.2.
- `MontgomeryReduction.build_gate_level()`, `BarrettReduction.build_gate_level()`, `rev_mod_add()`, and `rev_mod_mul()` raise `NotImplementedError` in v0.1.0.
- `GF(2^m)` and `Keccak-f[1600]` rows in `bench/cross_sdk_table.py` are stubs.
