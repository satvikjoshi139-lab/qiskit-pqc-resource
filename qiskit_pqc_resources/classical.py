"""Bit-exact classical reference implementations.

Reference only — used by verifier.py to validate quantum circuits.
Pure Python with no NumPy or Qiskit imports.
"""

from __future__ import annotations

from qiskit_pqc_resources.params import NTTParams


def _prime_factors(x: int) -> list[int]:
    """Return distinct prime factors of ``x`` via trial division."""
    factors: list[int] = []
    d = 2
    while d * d <= x:
        if x % d == 0:
            factors.append(d)
            while x % d == 0:
                x //= d
        d += 1
    if x > 1:
        factors.append(x)
    return factors


def _primitive_nth_root(n: int, q: int) -> int:
    """Find a primitive ``n``-th root of unity modulo prime ``q``."""
    if (q - 1) % n != 0:
        raise ValueError(f"q - 1 ({q - 1}) must be divisible by n ({n})")
    phi = q - 1
    factors = _prime_factors(phi)
    for g in range(2, q):
        if all(pow(g, phi // p, q) != 1 for p in factors):
            return pow(g, phi // n, q)
    raise ValueError(f"No primitive {n}-th root of unity found mod {q}")


def _bit_reverse(x: int, bits: int) -> int:
    result = 0
    for _ in range(bits):
        result = (result << 1) | (x & 1)
        x >>= 1
    return result


def montgomery_mul(a: int, b: int, q: int, R: int) -> int:  # noqa: N803
    """Montgomery modular multiplication (REDC).

    Reference only — used by verifier.py to validate quantum circuits.
    Computes ``a * b * R^{-1} mod q`` for ``gcd(R, q) == 1`` and ``R > 0``.
    """
    if q <= 0 or R <= 0:
        raise ValueError(f"q and R must be positive, got q={q}, R={R}")
    q_inv = (-pow(q, -1, R)) % R
    t = a * b
    m = ((t % R) * q_inv) % R
    u = (t + m * q) // R
    while u >= q:
        u -= q
    return u


def barrett_reduce(a: int, q: int) -> int:
    """Barrett modular reduction.

    Reference only — used by verifier.py to validate quantum circuits.
    Computes ``a mod q`` using precomputed ``mu = floor(4^k / q)`` with
    ``k = q.bit_length()``.
    """
    if q <= 0:
        raise ValueError(f"Modulus q must be positive, got {q}")
    if a < 0:
        return a % q
    k = q.bit_length()
    if a >= (1 << (2 * k)):
        return a % q
    mu = (1 << (2 * k)) // q
    q_hat = (a * mu) >> (2 * k)
    r = a - q_hat * q
    while r >= q:
        r -= q
    while r < 0:
        r += q
    return r


def _cooley_tukey(poly: list[int], q: int, root: int) -> list[int]:
    """Iterative radix-2 Cooley-Tukey NTT core over ``Z_q``."""
    n = len(poly)
    log_n = n.bit_length() - 1
    a = [poly[_bit_reverse(i, log_n)] % q for i in range(n)]

    length = 2
    while length <= n:
        half = length // 2
        w_len = pow(root, n // length, q)
        for start in range(0, n, length):
            w = 1
            for j in range(half):
                u = a[start + j]
                v = (a[start + j + half] * w) % q
                a[start + j] = (u + v) % q
                a[start + j + half] = (u - v) % q
                w = (w * w_len) % q
        length <<= 1
    return a


def ntt_classical(poly: list[int], params: NTTParams) -> list[int]:
    """Forward radix-2 Cooley-Tukey NTT over ``Z_q``.

    Reference only — used by verifier.py to validate quantum circuits.
    Uses standard radix-2 ordering: ``Y_k = sum_j poly[j] * omega^{j*k} mod q``.

    TODO: FIPS 203 §4.3 specifies a bit-reversed / zeta-indexed incomplete
    7-layer NTT for ML-KEM (n=256, q=3329). Carry this note into ntt.py in
    Phase 3 so ML-KEM-specific ordering is handled explicitly.
    """
    if len(poly) != params.n:
        raise ValueError(f"Expected polynomial of length {params.n}, got {len(poly)}")
    omega = _primitive_nth_root(params.n, params.q)
    return _cooley_tukey(poly, params.q, omega)


def intt_classical(poly: list[int], params: NTTParams) -> list[int]:
    """Inverse radix-2 Cooley-Tukey NTT over ``Z_q``.

    Reference only — used by verifier.py to validate quantum circuits.
    """
    if len(poly) != params.n:
        raise ValueError(f"Expected polynomial of length {params.n}, got {len(poly)}")
    omega = _primitive_nth_root(params.n, params.q)
    omega_inv = pow(omega, -1, params.q)
    n_inv = pow(params.n, -1, params.q)
    transformed = _cooley_tukey(poly, params.q, omega_inv)
    return [(x * n_inv) % params.q for x in transformed]
