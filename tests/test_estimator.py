"""Tests for symbolic resource estimation (Phase 4)."""

from __future__ import annotations

import time

import pytest

from qiskit_pqc_resources.estimator import (
    MAGIC_FACTORY_OVERHEAD,
    NIST_MAXDEPTH,
    QuantumNTT,
    ResourceEstimate,
    estimate_ntt_resources,
)
from qiskit_pqc_resources.modular import BarrettReduction, MontgomeryReduction
from qiskit_pqc_resources.params import NTTParams


def test_ml_kem_estimate_runs_under_1s() -> None:
    params = NTTParams.ml_kem()
    t0 = time.perf_counter()
    est = QuantumNTT(params).estimate_resources()
    elapsed = time.perf_counter() - t0
    assert isinstance(est, ResourceEstimate)
    assert elapsed < 1.0


def test_ml_kem_estimate_plausible_values() -> None:
    est = QuantumNTT(NTTParams.ml_kem()).estimate_resources()
    assert est.primitive == "QuantumNTT"
    assert est.logical_qubits == 3125
    assert est.ancilla_qubits == 53
    assert est.toffoli_count == 1_622_016
    assert est.t_count == 7 * est.toffoli_count
    assert est.t_depth == 3 * est.toffoli_count
    assert est.t_depth >= 3
    assert isinstance(est.nist_maxdepth_ok, bool)
    assert est.nist_maxdepth_ok is True


def test_ml_dsa_estimate_plausible_values() -> None:
    est = QuantumNTT(NTTParams.ml_dsa()).estimate_resources()
    assert est.primitive == "QuantumNTT"
    assert est.logical_qubits == 5985
    assert est.ancilla_qubits == 97
    assert est.toffoli_count == 5_699_584
    assert est.t_count == 7 * est.toffoli_count
    assert est.t_depth == 3 * est.toffoli_count
    assert est.t_depth >= 3
    assert isinstance(est.nist_maxdepth_ok, bool)
    assert est.nist_maxdepth_ok is True


def test_scaling_with_n() -> None:
    counts = [
        estimate_ntt_resources(NTTParams(n=n, q=17, bit_width=4)).toffoli_count
        for n in (4, 8, 16, 32)
    ]
    assert counts == sorted(counts)
    assert len(set(counts)) == len(counts)
    m = (17).bit_length()
    for n, count in zip((4, 8, 16, 32), counts, strict=True):
        expected = (n // 2) * (n.bit_length() - 1) * (10 * m * m + 12 * m)
        assert count == expected


def test_scaling_with_m() -> None:
    est_small = estimate_ntt_resources(NTTParams(n=256, q=17, bit_width=4))
    est_kem = estimate_ntt_resources(NTTParams.ml_kem())
    assert est_kem.toffoli_count > est_small.toffoli_count


def test_nist_maxdepth_boundary() -> None:
    threshold = NIST_MAXDEPTH // MAGIC_FACTORY_OVERHEAD
    ok_est = ResourceEstimate.from_gate_counts(
        primitive="Test",
        algorithm="boundary",
        logical_qubits=1,
        toffoli_count=1,
        t_count=7,
        t_depth=threshold - 1,
        cnot_count=2,
        ancilla_qubits=0,
        depth=4,
    )
    fail_est = ResourceEstimate.from_gate_counts(
        primitive="Test",
        algorithm="boundary",
        logical_qubits=1,
        toffoli_count=1,
        t_count=7,
        t_depth=threshold + 1,
        cnot_count=2,
        ancilla_qubits=0,
        depth=4,
    )
    assert ok_est.nist_maxdepth_ok is True
    assert fail_est.nist_maxdepth_ok is False


def test_ntt_estimate_components_match_montgomery_and_barrett() -> None:
    params = NTTParams.ml_kem()
    mont = MontgomeryReduction.estimate(params)
    barr = BarrettReduction.estimate(params)
    ntt = QuantumNTT(params).estimate_resources()
    # The per-butterfly formula in estimator.py uses:
    #   1 mod add (2m^2+2m) + 1 mod sub (2m^2+2m)
    #   + 2 Montgomery reductions (2 * mont.toffoli_count)
    #   + 1 twiddle mul (2m^2+2m)
    m = params.q.bit_length()
    assert mont.toffoli_count == 2 * m * m + 3 * m
    assert ntt.toffoli_count == (params.n // 2) * (params.n.bit_length() - 1) * (
        10 * m * m + 12 * m
    )
    # Barrett is currently unused in the per-butterfly formula (documented TODO)
    # but confirm it still runs cleanly and returns a valid estimate.
    assert barr.toffoli_count > 0


@pytest.mark.parametrize("factory", [NTTParams.ml_kem, NTTParams.ml_dsa])
def test_convenience_function_matches_method(factory: object) -> None:
    assert callable(factory)
    params = factory()
    assert estimate_ntt_resources(params) == QuantumNTT(params).estimate_resources()


def test_ml_kem_fips203_exact_butterflies() -> None:
    params = NTTParams.ml_kem_fips203()
    est = estimate_ntt_resources(params, exact_fips203=True)
    assert est.primitive == "QuantumNTT_FIPS203"
    assert "896 butterflies" in est.notes
    m = params.q.bit_length()
    assert est.toffoli_count == 896 * (6 * m * m + 7 * m)


def test_ml_kem_fips203_runtime_under_1s() -> None:
    params = NTTParams.ml_kem_fips203()
    t0 = time.perf_counter()
    est = estimate_ntt_resources(params, exact_fips203=True)
    elapsed = time.perf_counter() - t0
    assert isinstance(est, ResourceEstimate)
    assert elapsed < 1.0


def test_ml_kem_fips203_values_plausible() -> None:
    est = estimate_ntt_resources(NTTParams.ml_kem_fips203())
    assert est.primitive == "QuantumNTT_FIPS203"
    assert est.logical_qubits == 3125
    assert est.ancilla_qubits == 53
    assert est.toffoli_count == 849_408
    assert est.t_count == 7 * est.toffoli_count
    assert est.t_depth == 3 * est.toffoli_count
    assert est.cnot_count > 0
    assert est.depth > 0
    assert isinstance(est.nist_maxdepth_ok, bool)
    assert est.nist_maxdepth_ok is True


def test_generic_vs_exact_different() -> None:
    generic = estimate_ntt_resources(NTTParams.ml_kem())
    exact = estimate_ntt_resources(NTTParams.ml_kem(), exact_fips203=True)
    assert exact.primitive == "QuantumNTT_FIPS203"
    assert generic.primitive == "QuantumNTT"
    assert exact.toffoli_count < generic.toffoli_count


def test_fips203_montgomery_fixed_R_2_16() -> None:  # noqa: N802
    params = NTTParams.ml_kem_fips203()
    est = estimate_ntt_resources(params)
    assert est.primitive == "QuantumNTT_FIPS203"
    assert "R=2^16" in est.notes
    m = params.q.bit_length()
    assert m == 12
    assert est.toffoli_count == 896 * (6 * m * m + 7 * m)


def test_parallel_t_depth_smaller_than_sequential() -> None:
    params = NTTParams.ml_kem_fips203()
    seq = QuantumNTT(params).estimate_resources(parallel_t_depth=False)
    par = QuantumNTT(params).estimate_resources(parallel_t_depth=True)
    assert par.t_depth <= seq.t_depth
    assert par.t_depth < seq.t_depth
    assert par.t_depth == 7 * 3 * (6 * params.q.bit_length())


def test_parallel_t_depth_scales_with_log_n() -> None:
    depths = [
        estimate_ntt_resources(NTTParams(n=n, q=17, bit_width=4), parallel_t_depth=True).t_depth
        for n in (4, 8, 16, 32)
    ]
    assert depths == sorted(depths)
    assert len(set(depths)) == len(depths)
    m = (17).bit_length()
    for n, d in zip((4, 8, 16, 32), depths, strict=True):
        layers = n.bit_length() - 1
        assert d == layers * 3 * (10 * m)
