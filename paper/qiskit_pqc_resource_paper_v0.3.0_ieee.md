# qiskit-pqc-resource: Dual-Mode Symbolic Fault-Tolerant Resource Estimation and Verifiable Qiskit Circuits for NIST Post-Quantum Cryptography Primitives

**Satvik Joshi**  
School of Computer Engineering, KIIT Deemed to be University, Bhubaneswar, India  
B.Tech CSE (expected 2027) · `satvikjoshi139@gmail.com`

*Software artifact submitted to the Qiskit Ecosystem (PR #1537; 5/5 checks green; reviewed by maintainer Luciano Bello, `@1ucian0`; awaiting merge). Zenodo concept DOI: `10.5281/zenodo.25756634`; v0.2.0 DOI: `10.5281/zenodo.25762348`; v0.3.0 DOI: `10.5281/zenodo.25860330`.*

---

**Abstract—***Evaluating the fault-tolerant quantum cost of newly standardized NIST post-quantum cryptography (PQC) primitives—ML-KEM (FIPS 203), ML-DSA (FIPS 204), and SLH-DSA (FIPS 205)—exposes a practical tooling gap. General-purpose SDKs such as Qiskit and PennyLane attempt to instantiate full Number Theoretic Transform (NTT) circuits containing millions of gates, exhausting laptop memory, whereas paper-level analytical formulas are rarely shipped as reproducible, tested software. We present `qiskit-pqc-resource` v0.3.0 (local/unreleased; v0.2.0 is live on PyPI), a dual-mode open-source Python framework that combines sub-millisecond symbolic resource estimation at NIST scale with runnable, verified toy-scale Qiskit circuits. For ML-KEM FIPS 203 Section 4.3 (`n=256, q=3329`), our incomplete 7-layer NTT model yields 896 butterflies, 849,408 Toffoli gates, 5,945,856 T gates, and 3,125 logical qubits (with shared ancillas); an opt-in layer-wise parallel scheduling model lowers T-depth from 2,548,224 (sequential) to 1,512 (~1,685x lower-bound reduction, excluding per-butterfly concurrent ancillas). Our `Keccak-f[1600]` estimator reports 38,400 Toffoli gates and 1,610 logical qubits across 24 rounds. Local offline probes against Google Qualtran 0.7.0 and Microsoft Azure Quantum Resource Estimator (`qdk 1.35.0`, deprecated legacy `qsharp.estimate` API) record per-call latencies of 0.014–0.025 ms for our symbolic estimator versus 0.155–0.235 ms (Qualtran) and 1.929–1.968 ms (Azure) on closest-analogue adder references. The package ships 58 automated tests (57 passed, 1 skipped by design; 59 with the added `R=2^16` Montgomery test), with v0.2.0 archived on Zenodo and submitted as Qiskit Ecosystem PR #1537.*

**Index Terms—***Post-quantum cryptography, resource estimation, Qiskit, fault-tolerant quantum computing, NTT, Keccak-f.*

---

## 1. INTRODUCTION & STATEMENT OF NEED

The publication of NIST's first post-quantum cryptography (PQC) standards—ML-KEM (FIPS 203), ML-DSA (FIPS 204), and SLH-DSA (FIPS 205) [1]–[3]—shifts quantum cryptanalysis from exploratory prototyping toward reproducible, fault-tolerant resource accounting. Security evaluations require transparent estimates of logical qubits, Toffoli counts, T-counts, T-depth, and NIST MAXDEPTH compliance for core subroutines such as the Number Theoretic Transform (NTT), modular reduction, and Keccak-f permutations.

In practice, existing quantum SDKs face a structural mismatch. Compiling a full 256-point ML-KEM NTT circuit inside Qiskit or PennyLane expands into hundreds of thousands to millions of gates, quickly exhausting memory on commodity laptops before any resource metric is emitted. Conversely, analytical tables published in cryptanalysis papers are rarely packaged as pip-installable, unit-tested software coupled with executable verification circuits. To our knowledge, no existing open-source library combines PQC-specific symbolic fault-tolerant estimation with runnable, ancilla-verified Qiskit toy circuits.

This paper presents `qiskit-pqc-resource` v0.3.0 (local development release; v0.2.0 is published on PyPI). Our contributions are:

- **Dual-mode framework:** Bridges millisecond closed-form symbolic estimation at NIST parameters with runnable toy-scale Qiskit circuits and exact truth-table verification.
- **FIPS 203 §4.3 ML-KEM NTT model:** Models the incomplete 7-layer NTT (128 × 7 = 896 butterflies) with a dedicated fixed-`R = 2^16` Montgomery branch alongside the generic 8-layer radix-2 baseline.
- **Parallel T-depth scheduling model:** Adds opt-in layer-wise `O(m log n)` T-depth estimation across `n/2` independent butterflies per NTT stage, reporting 1,512 vs 2,548,224 sequential as a shared-ancilla lower bound.
- **Verified gate-level reversible arithmetic:** Implements and verifies Cuccaro CDKM add/sub, in-place `rev_mod_add`, schoolbook `rev_mod_mul`, and Bennett compute-copy-uncompute Montgomery and Barrett reduction with zero uncomputed ancilla garbage.
- **Empirical cross-SDK probes:** Records local offline resource counts and latencies on closest-analogue adder references in Google Qualtran 0.7.0 and Microsoft Azure Quantum Resource Estimator (`qdk 1.35.0`, legacy `qsharp.estimate` API).
- **Community integration:** Packaged under Apache-2.0 with v0.2.0 live on PyPI and Zenodo, and submitted to the Qiskit Ecosystem as PR #1537 (5/5 checks green, maintainer-reviewed by `@1ucian0`).

## 2. ARCHITECTURE & METHODOLOGY

A core design principle of `qiskit-pqc-resource` is strict import isolation. The symbolic estimator, classical reference implementations, reversible gate-list builders, and Keccak-f module depend only on the Python standard library and NumPy. All Qiskit imports are quarantined inside `qiskit_adapter.py` (and invoked indirectly by `verifier.py`).

```text
qiskit_pqc_resources/
├── params.py         # NTTParams + ML-KEM/ML-DSA presets
├── classical.py      # bit-exact classical references
├── modular.py        # CDKM add/sub, rev_mod_add/mul, Montgomery/Barrett
├── ntt.py            # QuantumNTT, butterfly, constant-twiddle toy NTT
├── keccak.py         # KeccakF[1600] symbolic + KeccakF[25] toy
├── estimator.py      # ResourceEstimate dataclass + parallel T-depth
├── verifier.py       # sim_basis + Statevector ancilla checks
└── qiskit_adapter.py # to_qiskit() -> qiskit.QuantumCircuit
```

In **symbolic mode**, `estimate_ntt_resources()` and `KeccakF.estimate_resources()` evaluate closed-form algebraic gate-count models parameterized by polynomial degree `n`, modulus bit width `m = ceil(log2 q)`, and round count `r`. No gate objects are allocated. In **lab mode**, toy-scale gate lists (`x`, `cx`, `ccx` tuples) are converted into genuine `qiskit.QuantumCircuit` instances via `to_qiskit()` and verified against `classical.py` using either an exact pure-Python basis-state simulator (`sim_basis`) or Qiskit's deterministic `Statevector` backend.

## 3. EXACT FIPS 203 ML-KEM NTT & PARALLEL T-DEPTH RESULTS

Generic radix-2 NTT models assume `log2(n) = 8` layers for `n = 256`, yielding `128 × 8 = 1,024` butterflies. By contrast, FIPS 203 Section 4.3 specifies an incomplete 7-layer NTT for ML-KEM (`n = 256, q = 3329, m = 12`), resulting in `128 × 7 = 896` butterflies. In our generic baseline, each butterfly accounts for `10m^2 + 12m` Toffoli gates (1,584 at `m = 12`; 1,622,016 total). In our FIPS 203 branch (`exact_fips203=True` or `NTTParams.ml_kem_fips203()`), each butterfly composes one modular addition (`2m^2 + 2m = 312`), one modular subtraction (`2m^2 + 2m = 312`), and one Montgomery multiplication (`2m^2 + 3m = 324` placeholder pending exact Table 2/3 cross-check against Song et al. [4]), giving `C_bf = 948` Toffolis/butterfly and `896 × 948 = 849,408` total Toffoli gates.

Using the unancilla Toffoli decomposition of 7 T gates and T-depth 3 (Amy et al. [6]; Selinger [7]), FIPS 203 ML-KEM requires 5,945,856 T gates and 3,125 logical qubits (`256 × 12` state qubits + 53 shared ancillas). Under sequential scheduling (`parallel_t_depth=False`, default for backward compatibility), T-depth is `3 × 849,408 = 2,548,224`. Enabling `parallel_t_depth=True` models `O(m)` ripple T-depth per butterfly across `n/2` independent butterflies per stage: `7 × 3 × (6 × 12) = 1,512` (~1,685× lower). **Important qubit-accounting caveat:** parallel T-depth assumes shared ancillas (3,125 logical qubits) and is a scheduling-model lower bound; a full space-time model with per-butterfly ancillas for 128 concurrent butterflies would require `128 × per_butterfly_ancillas` additional qubits.

For ML-DSA (FIPS 204, `n = 256, q = 8380417, m = 23`), the generic model yields 5,699,584 Toffoli gates, 39,897,088 T gates, and 5,985 logical qubits. For `Keccak-f[1600]` across 24 rounds (following Amy et al. [8] with 10 reusable ancillas reflecting clean theta [10]), the estimator reports 38,400 Toffoli gates, 268,800 T gates, and 1,610 logical qubits.

**TABLE I — Symbolic Fault-Tolerant Resource Estimates (v0.3.0)**

| Primitive | Params | Toffoli | Logical Qubits | T-count | T-depth (seq) | T-depth (par)* | `nist_maxdepth_ok` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | :---: |
| `QuantumNTT_FIPS203` | `n=256, q=3329` | 849,408 | 3,125 | 5,945,856 | 2,548,224 | 1,512 | True |
| `QuantumNTT` (generic) | `n=256, q=3329` | 1,622,016 | 3,125 | 11,354,112 | 4,866,048 | — | True |
| `QuantumNTT` (ML-DSA) | `n=256, q=8380417` | 5,699,584 | 5,985 | 39,897,088 | 17,098,752 | — | True |
| `KeccakF` | `b=1600, r=24` | 38,400 | 1,610 | 268,800 | 115,200 | — | True |

*Notes: Unancilla Toffoli = 7 T gates, T-depth 3 [6], [7]. MAXDEPTH checks `(T-depth × 10) < 2^64`. Parallel T-depth (`*`) is a shared-ancilla scheduling-model lower bound excluding concurrent per-butterfly ancillas.*

## 4. CROSS-SDK EMPIRICAL EVALUATION (QUALTRAN & AZURE QRE)

We probed `qiskit-pqc-resource` v0.3.0 locally alongside Google Qualtran 0.7.0 [11] and Microsoft Azure Quantum Resource Estimator (`qdk 1.35.0`, `qsharp 1.31.0`) [12] using `bench/cross_sdk_table.py`. Neither Qualtran 0.7.0 nor Azure QRE ships a native ML-KEM NTT or `Keccak-f[1600]` building block, so Table II reports their closest available arithmetic analogue:

- **Qualtran 0.7.0:** `Add(QUInt(m))` per-butterfly adder evaluated via `get_cost_value(bloq, QECGatesCost())`, mapping `and_bloq` to Toffoli-class when `toffoli` is absent/zero.
- **Azure QRE (`qdk 1.35.0`):** Offline legacy `qsharp.estimate()` on an `m`-bit ripple-carry adder (`CCNOT`/`CNOT`/`ResetAll`), normalizing `cczCount` as Toffoli-class. This legacy API is deprecated in favor of `qdk.qre` and is pinned to `qdk 1.35.0` for reproducibility.

**TABLE II — Cross-SDK Empirical Comparison (Local Offline Probes)**

| Primitive | Params | `qiskit-pqc-resource` | Qualtran* | Azure QRE* | `runtime_ms` (self) | `runtime_ms` (Qualtran) | `runtime_ms` (Azure) |
| --- | --- | --- | --- | --- | ---: | ---: | ---: |
| `QuantumNTT_FIPS203` | `n=256, q=3329` | 849,408 / 3,125 | 11 / 24 | 12 / 36 | 0.025 | 0.235 | 1.929 |
| `QuantumNTT` | `n=256, q=8380417` | 5,699,584 / 5,985 | 22 / 46 | 23 / 69 | 0.015 | 0.155 | 1.968 |
| `KeccakF` | `b=1600, r=24` | 38,400 / 1,610 | N/A | N/A | 0.014 | N/A | N/A |

*\*Notes: Closest-analogue per-butterfly references (not full NTTs). Resource cells show `(Toffoli-class / qubits)`. Timing columns reflect wall-clock latency across different workloads (closed-form symbolic evaluation vs Bloq cost-graph query vs Q# offline compilation) and are not an apples-to-apples throughput benchmark.*

## 5. VERIFICATION METHODOLOGY

Every reversible gate-level primitive in v0.3.0 is validated along two axes: (a) output equivalence against pure-Python classical references in `classical.py` or `keccak_f25_classical()`, and (b) complete ancilla uncomputation confirming every scratch, carry, and flag qubit returns to `|0>`.

Because `x`/`cx`/`ccx` circuits preserve computational basis states, our exact pure-Python simulator (`sim_basis`) runs in `O(1)` memory. To verify end-to-end Qiskit integration, `qiskit_adapter.to_qiskit()` builds real `qiskit.QuantumCircuit` objects (`qiskit>=2.0,<3`) and `verifier.py` executes `qiskit.quantum_info.Statevector` on 20-qubit toy butterflies (`m = 3, q = 5`). Any dirty ancilla raises an actionable diagnostic such as `"Ancilla qubit 12 not uncomputed for (u=3, v=7): measured |1>"`.

**TABLE III — Gate-Level and Statevector Verification Summary**

| Primitive / Module | Width / Params | Method | Coverage | Status |
| --- | --- | --- | --- | :---: |
| `cdkm_add` / `cdkm_sub` | `m=3 (8×8), m=4 (16×16)` | `sim_basis` | Exhaustive (64 & 256 pairs) | Pass |
| `rev_mod_add` | `m=3 q=5, m=4 q=11` | `sim_basis` | Exhaustive (25 & 121 pairs) | Pass |
| `rev_mod_mul` | `m=3 q=5, m=4 q=11` | `sim_basis` | Exhaustive (25) / 50 samples | Pass |
| Montgomery / Barrett | `q=17 (q.bit_length()=5, R=32)` | `sim_basis` | 30 random pairs vs classical | Pass |
| Montgomery (FIPS 203 branch) | `m=12 q=3329 (R=65536)` | `sim_basis` | Layout check + 3 pairs (10s guard) | Added (v0.3.0) |
| Toy Butterfly (`w=1`) | `m=3 q=5 (20 qubits)` | Qiskit `Statevector` | 2 SV pairs + 25 basis pairs | Pass |
| Toy NTT (4-pt, `w=13`) | `n=4 q=17 (85 qubits)` | `sim_basis` | 200 random polynomials | Pass |
| Toy `Keccak-f[25]` | `w=1, 12 rds (35 qubits)` | `sim_basis` + Qiskit | 3 states + `QuantumCircuit` | Pass |

*Note: v0.3.0 baseline suite has 58 tests (57 passed, 1 skipped by design when Qualtran is installed), plus the newly added `R=2^16` Montgomery test (59 total). Static checks (`ruff check .`, `mypy qiskit_pqc_resources`) are clean across 9 source files.*

## 6. RELATED WORK

Song et al. [4] presented tailored NTT and inverse NTT quantum circuits for CRYSTALS-Kyber (now ML-KEM), providing foundational decomposition guidance for our generic `m`-bit and FIPS 203 models. For reversible arithmetic, we build directly on Cuccaro et al.'s CDKM ripple-carry adder [5] and the standard unancilla Toffoli T-count/T-depth decompositions of Amy et al. [6] and Selinger [7]. For SHA-3 / Keccak-f, our estimator draws on Amy et al. [8], Song et al. [9] (low-depth SHA-3), and IBM Research [10] (clean reversible theta with 5 reusable parity ancillas). General-purpose resource estimators such as Google's Qualtran [11] and Microsoft's Azure QRE [12] provide rich abstractions for generic quantum algorithms but do not currently ship PQC-specific symbolic NTT estimators with paired Qiskit toy verification. Additional standards and tooling references include Qiskit [13] and our archived software artifact [14].

## 7. LIMITATIONS & FUTURE WORK

We make no claim of new asymptotic bounds or cryptanalytic proofs; our contribution is reproducible dual-mode engineering and honest empirical cross-SDK probes. Key limitations include: (i) Qualtran 0.7.0 and Azure QRE lack native ML-KEM NTT Bloqs, restricting Table II to closest-analogue adder references; (ii) Azure's legacy `qsharp.estimate` API is deprecated in favor of `qdk.qre`; (iii) parallel T-depth (1,512) assumes shared ancillas and is a lower bound excluding concurrent per-butterfly ancillas; (iv) sequential T-depth remains the default for backward compatibility; (v) `v0.3.0` is local/unreleased while `v0.2.0` is the latest release on PyPI; and (vi) toy `Keccak-f[25]` operates on 1-bit lanes (`w = 1`, 12 rounds) rather than full 64-bit lanes. Future work includes native Qualtran and `qdk.qre` NTT circuit implementations, exact cross-checked Song et al. [4] Table 2/3 constants, and end-to-end Grover oracle estimates for ML-KEM-512/768/1024.

## 8. AVAILABILITY & REPRODUCIBILITY

- **GitHub:** `https://github.com/satvikjoshi139-lab/qiskit-pqc-resource`
- **PyPI:** `pip install qiskit-pqc-resource` (v0.2.0 live; v0.3.0 local/unreleased)
- **Zenodo:** Concept DOI `10.5281/zenodo.25756634`; v0.2.0 DOI `10.5281/zenodo.25762348`; v0.3.0 DOI `10.5281/zenodo.25860330`
- **Qiskit Ecosystem:** PR #1537 (5/5 automated checks green, reviewed by `@1ucian0`, awaiting merge)
- **License:** Apache License 2.0 (verbatim `LICENSE` at repository root)
- **Environment:** Python 3.12.3, Qiskit 2.6.3 (`qiskit>=2.0,<3`), Qualtran 0.7.0, `qdk 1.35.0` (`qsharp 1.31.0`), pytest 9.0.2, ruff 0.17.8, mypy 2.5.0

## 9. REFERENCES

[1] NIST, "Module-Lattice-Based Key-Encapsulation Mechanism Standard," FIPS 203, 2024.  
[2] NIST, "Module-Lattice-Based Digital Signature Standard," FIPS 204, 2024.  
[3] NIST, "Stateless Hash-Based Digital Signature Standard," FIPS 205, 2024.  
[4] G. Song, K. Jang, S. Eum, M. Sim, and H. Seo, "NTT and inverse NTT quantum circuits in CRYSTALS-Kyber for post-quantum security evaluation," *Appl. Sci.*, vol. 13, no. 18, p. 10373, 2023. doi: 10.3390/app131810373.  
[5] S. A. Cuccaro, T. G. Draper, S. A. Kutin, and D. P. Moulton, "A new quantum ripple-carry addition circuit," arXiv:quant-ph/0410184, 2004.  
[6] M. Amy, D. Maslov, M. Mosca, and M. Roetteler, "A meet-in-the-middle algorithm for fast synthesis of depth-optimal quantum circuits," *IEEE Trans. Comput.-Aided Design Integr. Circuits Syst.*, vol. 32, no. 6, pp. 818–830, 2013.  
[7] P. Selinger, "Quantum circuits of T-depth one," *Phys. Rev. A*, vol. 87, no. 4, p. 042302, 2013.  
[8] M. Amy, O. Di Matteo, V. Gheorghiu, M. Mosca, A. Parent, and J. Schanck, "Estimating the cost of generic quantum pre-image attacks on SHA-2 and SHA-3," in *Proc. SAC*, 2016, pp. 317–337.  
[9] G. Song, K. Jang, H. Kim, and H. Seo, "Improved low-depth SHA3 quantum circuit," *Appl. Sci.* / IACR ePrint, 2023.  
[10] IBM Research, "Clean and resource-efficient quantum circuits for SHA-3," in *Proc. IEEE QCE*, 2026.  
[11] Google Quantum AI, "Qualtran: Open-source quantum resource estimation library," v0.7.0, https://github.com/quantumlib/Qualtran.  
[12] Microsoft Quantum, "Azure Quantum Resource Estimator (`qdk`)," v1.35.0, https://github.com/microsoft/qdk.  
[13] IBM Quantum, "Qiskit: An open-source framework for quantum computing," v2.x, https://github.com/Qiskit/qiskit.  
[14] S. Joshi, "qiskit-pqc-resource: Symbolic resource estimation for post-quantum cryptography primitives," Zenodo, 2026. doi: 10.5281/zenodo.25756634 (concept), 10.5281/zenodo.25762348 (v0.2.0), 10.5281/zenodo.25860330 (v0.3.0).
