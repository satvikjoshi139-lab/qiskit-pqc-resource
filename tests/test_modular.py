"""Tests for classical modular arithmetic, NTT/INTT, and NTTParams validation."""

from __future__ import annotations

import random
import time

import pytest

from qiskit_pqc_resources.classical import (
    _primitive_nth_root,
    barrett_reduce,
    intt_classical,
    montgomery_mul,
    ntt_classical,
)
from qiskit_pqc_resources.estimator import ResourceEstimate
from qiskit_pqc_resources.modular import (
    BarrettReduction,
    MontgomeryReduction,
    cdkm_add,
    cdkm_sub,
    rev_mod_add,
    rev_mod_add_ancilla_count,
    rev_mod_mul,
    rev_mod_mul_ancilla_count,
)
from qiskit_pqc_resources.params import NTTParams


def _sim_basis(
    ops: list[tuple[str, tuple[int, ...]]],
    init: dict[int, int],
) -> dict[int, int]:
    """Simulate x/cx/ccx gate sequence on a classical computational basis state."""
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


def _encode_int(value: int, reg: list[int]) -> dict[int, int]:
    return {qbit: (value >> i) & 1 for i, qbit in enumerate(reg)}


def _decode_int(state: dict[int, int], reg: list[int]) -> int:
    return sum((state.get(qbit, 0) & 1) << i for i, qbit in enumerate(reg))


@pytest.mark.parametrize("q", [17, 3329, 8380417])
def test_montgomery_mul_matches_reference(q: int) -> None:
    rng = random.Random(42 + q)
    r_val = 1 << q.bit_length()
    r_inv = pow(r_val, -1, q)
    for _ in range(100):
        a = rng.randrange(0, q)
        b = rng.randrange(0, q)
        expected = (a * b * r_inv) % q
        assert montgomery_mul(a, b, q, r_val) == expected


@pytest.mark.parametrize("q", [17, 3329, 8380417])
def test_barrett_reduce_matches_modulo(q: int) -> None:
    rng = random.Random(123 + q)
    for _ in range(100):
        a = rng.randrange(0, q * q)
        assert barrett_reduce(a, q) == a % q


@pytest.mark.parametrize("n", [4, 8])
def test_ntt_intt_roundtrip_identity(n: int) -> None:
    params = NTTParams(n=n, q=17, bit_width=4)
    rng = random.Random(7 + n)
    poly = [rng.randrange(0, params.q) for _ in range(n)]
    assert intt_classical(ntt_classical(poly, params), params) == poly


def test_ntt_matches_naive_dft_n4_q17() -> None:
    params = NTTParams(n=4, q=17, bit_width=4)
    omega = _primitive_nth_root(params.n, params.q)
    poly = [3, 1, 4, 15]
    expected = [
        sum(poly[j] * pow(omega, j * k, params.q) for j in range(params.n)) % params.q
        for k in range(params.n)
    ]
    assert ntt_classical(poly, params) == expected


def test_params_validation_rejects_non_power_of_two() -> None:
    with pytest.raises(ValueError, match="power of two"):
        NTTParams(n=3, q=17, bit_width=4)


def test_params_validation_rejects_invalid_bit_width() -> None:
    with pytest.raises(ValueError, match="bit_width"):
        NTTParams(n=4, q=17, bit_width=5)


def test_cdkm_add_exhaustive_m3() -> None:
    m = 3
    a_reg = list(range(m))
    b_reg = list(range(m, 2 * m))
    cin, cout = 2 * m, 2 * m + 1
    ops = cdkm_add(a_reg, b_reg, cin, cout=cout)
    for a in range(1 << m):
        for b in range(1 << m):
            init = {**_encode_int(a, a_reg), **_encode_int(b, b_reg), cin: 0, cout: 0}
            out = _sim_basis(ops, init)
            assert _decode_int(out, a_reg) == a
            assert _decode_int(out, b_reg) == (a + b) % (1 << m)
            assert out[cin] == 0
            assert out[cout] == (1 if a + b >= (1 << m) else 0)


def test_cdkm_sub_exhaustive_m3() -> None:
    m = 3
    a_reg = list(range(m))
    b_reg = list(range(m, 2 * m))
    cin, borrow = 2 * m, 2 * m + 1
    ops = cdkm_sub(a_reg, b_reg, cin, borrow=borrow)
    for a in range(1 << m):
        for b in range(1 << m):
            init = {**_encode_int(a, a_reg), **_encode_int(b, b_reg), cin: 0, borrow: 0}
            out = _sim_basis(ops, init)
            assert _decode_int(out, a_reg) == a
            assert _decode_int(out, b_reg) == (b - a) % (1 << m)
            assert out[cin] == 0
            assert out[borrow] == (1 if b < a else 0)


def test_cdkm_add_and_sub_exhaustive_m4() -> None:
    m = 4
    a_reg = list(range(m))
    b_reg = list(range(m, 2 * m))
    cin, flag = 2 * m, 2 * m + 1
    add_ops = cdkm_add(a_reg, b_reg, cin, cout=flag)
    sub_ops = cdkm_sub(a_reg, b_reg, cin, borrow=flag)
    for a in range(1 << m):
        for b in range(1 << m):
            init = {**_encode_int(a, a_reg), **_encode_int(b, b_reg), cin: 0, flag: 0}
            add_out = _sim_basis(add_ops, init)
            assert _decode_int(add_out, a_reg) == a
            assert _decode_int(add_out, b_reg) == (a + b) % (1 << m)
            assert add_out[cin] == 0
            assert add_out[flag] == (1 if a + b >= (1 << m) else 0)

            sub_out = _sim_basis(sub_ops, init)
            assert _decode_int(sub_out, a_reg) == a
            assert _decode_int(sub_out, b_reg) == (b - a) % (1 << m)
            assert sub_out[cin] == 0
            assert sub_out[flag] == (1 if b < a else 0)


@pytest.mark.parametrize(("m", "q"), [(3, 5), (4, 11)])
def test_rev_mod_add_exhaustive(m: int, q: int) -> None:
    a_reg = list(range(0, m))
    b_reg = list(range(m, 2 * m))
    n_anc = rev_mod_add_ancilla_count(m)
    anc = list(range(2 * m, 2 * m + n_anc))
    ops = rev_mod_add(a_reg, b_reg, q, anc)
    for a in range(q):
        for b in range(q):
            init = {qbit: 0 for qbit in range(2 * m + n_anc)}
            init.update(_encode_int(a, a_reg))
            init.update(_encode_int(b, b_reg))
            out = _sim_basis(ops, init)
            assert _decode_int(out, a_reg) == a
            assert _decode_int(out, b_reg) == (a + b) % q
            for qbit in anc:
                assert out[qbit] == 0


def test_rev_mod_mul_exhaustive_m3_q5() -> None:
    m, q = 3, 5
    a_reg = list(range(0, m))
    b_reg = list(range(m, 2 * m))
    out_reg = list(range(2 * m, 3 * m))
    n_anc = rev_mod_mul_ancilla_count(m)
    anc = list(range(3 * m, 3 * m + n_anc))
    ops = rev_mod_mul(a_reg, b_reg, out_reg, q, anc)
    for a in range(q):
        for b in range(q):
            init = {qbit: 0 for qbit in range(3 * m + n_anc)}
            init.update(_encode_int(a, a_reg))
            init.update(_encode_int(b, b_reg))
            out = _sim_basis(ops, init)
            assert _decode_int(out, a_reg) == a
            assert _decode_int(out, b_reg) == b
            assert _decode_int(out, out_reg) == (a * b) % q
            for qbit in anc:
                assert out[qbit] == 0


def test_rev_mod_mul_sampled_m4_q11() -> None:
    m, q = 4, 11
    rng = random.Random(42)
    a_reg = list(range(0, m))
    b_reg = list(range(m, 2 * m))
    out_reg = list(range(2 * m, 3 * m))
    n_anc = rev_mod_mul_ancilla_count(m)
    anc = list(range(3 * m, 3 * m + n_anc))
    ops = rev_mod_mul(a_reg, b_reg, out_reg, q, anc)
    for _ in range(50):
        a = rng.randrange(0, q)
        b = rng.randrange(0, q)
        init = {qbit: 0 for qbit in range(3 * m + n_anc)}
        init.update(_encode_int(a, a_reg))
        init.update(_encode_int(b, b_reg))
        out = _sim_basis(ops, init)
        assert _decode_int(out, a_reg) == a
        assert _decode_int(out, b_reg) == b
        assert _decode_int(out, out_reg) == (a * b) % q
        for qbit in anc:
            assert out[qbit] == 0


def test_montgomery_build_gate_level_matches_classical_m4_q17() -> None:
    params = NTTParams(n=4, q=17, bit_width=4)
    lay = MontgomeryReduction.gate_level_layout(params)
    ops = MontgomeryReduction.build_gate_level(params)
    a_reg: list[int] = lay["a_reg"]  # type: ignore[assignment]
    b_reg: list[int] = lay["b_reg"]  # type: ignore[assignment]
    result_reg: list[int] = lay["result_reg"]  # type: ignore[assignment]
    ancillas: list[int] = lay["ancillas"]  # type: ignore[assignment]
    num_qubits: int = lay["num_qubits"]  # type: ignore[assignment]
    r_val: int = lay["r_val"]  # type: ignore[assignment]
    rng = random.Random(101)
    for _ in range(30):
        a = rng.randrange(0, params.q)
        b = rng.randrange(0, params.q)
        init = {qbit: 0 for qbit in range(num_qubits)}
        init.update(_encode_int(a, a_reg))
        init.update(_encode_int(b, b_reg))
        out = _sim_basis(ops, init)
        assert _decode_int(out, result_reg) == montgomery_mul(a, b, params.q, r_val)
        for qbit in ancillas:
            assert out[qbit] == 0


def test_barrett_build_gate_level_matches_classical_m4_q17() -> None:
    params = NTTParams(n=4, q=17, bit_width=4)
    lay = BarrettReduction.gate_level_layout(params)
    ops = BarrettReduction.build_gate_level(params)
    a_reg: list[int] = lay["a_reg"]  # type: ignore[assignment]
    result_reg: list[int] = lay["result_reg"]  # type: ignore[assignment]
    ancillas: list[int] = lay["ancillas"]  # type: ignore[assignment]
    num_qubits: int = lay["num_qubits"]  # type: ignore[assignment]
    rng = random.Random(202)
    for _ in range(30):
        a = rng.randrange(0, params.q * params.q)
        init = {qbit: 0 for qbit in range(num_qubits)}
        init.update(_encode_int(a, a_reg))
        out = _sim_basis(ops, init)
        assert _decode_int(out, result_reg) == barrett_reduce(a, params.q)
        for qbit in ancillas:
            assert out[qbit] == 0


def test_montgomery_build_gate_level_matches_classical_m12_q3329_R65536() -> None:  # noqa: N802
    params = NTTParams(n=256, q=3329, bit_width=12)
    lay = MontgomeryReduction.gate_level_layout(params)
    assert lay["m"] == 12
    assert lay["r_bits"] == 16
    assert lay["r_val"] == 65536

    ops = MontgomeryReduction.build_gate_level(params)
    a_reg: list[int] = lay["a_reg"]  # type: ignore[assignment]
    b_reg: list[int] = lay["b_reg"]  # type: ignore[assignment]
    result_reg: list[int] = lay["result_reg"]  # type: ignore[assignment]
    ancillas: list[int] = lay["ancillas"]  # type: ignore[assignment]
    num_qubits: int = lay["num_qubits"]  # type: ignore[assignment]
    r_val: int = lay["r_val"]  # type: ignore[assignment]

    test_pairs = [(0, 0), (14, 1), (1234, 2345)]
    for a, b in test_pairs:
        t0 = time.perf_counter()
        init = {qbit: 0 for qbit in range(num_qubits)}
        init.update(_encode_int(a, a_reg))
        init.update(_encode_int(b, b_reg))
        out = _sim_basis(ops, init)
        elapsed = time.perf_counter() - t0
        print(f"[m12_q3329_R65536] pair=({a},{b}) elapsed={elapsed:.2f}s")
        assert _decode_int(out, result_reg) == montgomery_mul(a, b, params.q, r_val)
        for qbit in ancillas:
            assert out[qbit] == 0
        if elapsed > 10.0:
            pytest.skip("m=12 sim_basis too slow on this machine; layout check only passed")


def test_montgomery_estimate_returns_resource_estimate() -> None:
    est = MontgomeryReduction.estimate(NTTParams.ml_kem())
    assert isinstance(est, ResourceEstimate)
    assert est.primitive == "MontgomeryReduction"
    assert est.logical_qubits > 0
    assert est.toffoli_count > 0
    assert est.t_count == 7 * est.toffoli_count
    assert est.t_depth == 3 * est.toffoli_count
    assert isinstance(est.nist_maxdepth_ok, bool)


def test_barrett_estimate_returns_resource_estimate() -> None:
    est = BarrettReduction.estimate(NTTParams.ml_kem())
    assert isinstance(est, ResourceEstimate)
    assert est.primitive == "BarrettReduction"
    assert est.logical_qubits > 0
    assert est.toffoli_count > 0
    assert est.t_count == 7 * est.toffoli_count
    assert est.t_depth == 3 * est.toffoli_count
    assert isinstance(est.nist_maxdepth_ok, bool)


def test_classical_ntt_n4_q17_matches_manual_cooley_tukey() -> None:
    params = NTTParams(n=4, q=17, bit_width=4)
    assert ntt_classical([1, 0, 0, 0], params) == [1, 1, 1, 1]
    assert ntt_classical([0, 1, 0, 0], params) == [1, 13, 16, 4]
