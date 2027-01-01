"""Reversible modular arithmetic primitives and symbolic reduction estimators.

Framework-agnostic core: does not import Qiskit.

Gate-level scope (v0.3.0):
    - ``cdkm_add``: Cuccaro CDKM MAJ/UMA in-place ripple-carry adder
      ``b_reg <- (a + b) mod 2^k``, optional ``cout ^= carry_out``.
    - ``cdkm_sub``: True two's-complement in-place ripple-carry subtractor
      ``b_reg <- (b - a) mod 2^k``, optional ``borrow ^= (1 if b < a else 0)``.
    - ``rev_mod_add``: In-place reversible modular adder ``b <- (a + b) mod q``
      with clean flag uncomputation (``m + 4`` ancillas).
    - ``rev_mod_mul``: Schoolbook shift-and-add modular multiplier
      ``out <- (out + a * b) mod q`` with non-aliased doubling chain
      (``m^2 + 2*m + 4`` ancillas).
    - ``MontgomeryReduction`` / ``BarrettReduction``: both ``estimate()`` and
      Bennett compute-copy-uncompute ``build_gate_level()`` implemented.

Toffoli decomposition choice:
    Unancilla Toffoli = 7 T gates, T-depth 3 (Amy et al. 2013 / Selinger 2013).
    (Alternative: Jones 2013 uses 4 T gates + 1 clean ancilla per Toffoli.)

Resource formula citation:
    Song et al. 2023, Appl. Sci. 13(18), 10373.
"""

from __future__ import annotations

from qiskit_pqc_resources.estimator import ResourceEstimate
from qiskit_pqc_resources.params import NTTParams

GateOp = tuple[str, tuple[int, ...]]

TOFFOLI_T_COUNT: int = 7  # Amy et al. 2013 / Selinger 2013 (unancilla)
TOFFOLI_T_DEPTH: int = 3  # Amy et al. 2013 / Selinger 2013 (unancilla)


def _effective_bit_width(params: NTTParams) -> int:
    """Return ``m = max(params.bit_width, params.q.bit_length())``.

    Ensures toy parameters keep their circuit width while ML-KEM (q=3329) uses
    m=12 and ML-DSA (q=8380417) uses m=23.
    """
    return max(params.bit_width, params.q.bit_length())


def _inverse_ops(ops: list[GateOp]) -> list[GateOp]:
    """Return exact inverse of a self-inverse-gate sequence (x, cx, ccx)."""
    return list(reversed(ops))


def _load_constant(value: int, reg: list[int], control: int | None = None) -> list[GateOp]:
    """XOR classical ``value`` into ``reg`` (optionally controlled on ``control``)."""
    ops: list[GateOp] = []
    for i, qbit in enumerate(reg):
        if (value >> i) & 1:
            if control is None:
                ops.append(("x", (qbit,)))
            else:
                ops.append(("cx", (control, qbit)))
    return ops


def _maj(c: int, b: int, a: int) -> list[GateOp]:
    """Cuccaro CDKM Majority (MAJ) gate."""
    return [
        ("cx", (a, b)),
        ("cx", (a, c)),
        ("ccx", (c, b, a)),
    ]


def _uma(c: int, b: int, a: int) -> list[GateOp]:
    """Cuccaro CDKM UnMajority and Add (UMA) gate."""
    return [
        ("ccx", (c, b, a)),
        ("cx", (a, c)),
        ("cx", (c, b)),
    ]


def cdkm_add(
    a_reg: list[int],
    b_reg: list[int],
    cin: int,
    cout: int | None = None,
) -> list[GateOp]:
    """In-place Cuccaro CDKM ripple-carry adder: ``b_reg <- (a + b + cin) mod 2^k``.

    Preserves ``a_reg`` and ``cin``. If ``cout`` is provided, XORs the
    carry-out bit into ``cout`` (polarity: ``cout`` flips iff
    ``a + b + cin >= 2^k``).
    """
    if len(a_reg) != len(b_reg):
        raise ValueError(f"Register lengths must match: {len(a_reg)} vs {len(b_reg)}")
    k = len(a_reg)
    if k == 0:
        return []
    ops: list[GateOp] = []
    ops.extend(_maj(cin, b_reg[0], a_reg[0]))
    for i in range(1, k):
        ops.extend(_maj(a_reg[i - 1], b_reg[i], a_reg[i]))
    if cout is not None:
        ops.append(("cx", (a_reg[k - 1], cout)))
    for i in range(k - 1, 0, -1):
        ops.extend(_uma(a_reg[i - 1], b_reg[i], a_reg[i]))
    ops.extend(_uma(cin, b_reg[0], a_reg[0]))
    return ops


def cdkm_sub(
    a_reg: list[int],
    b_reg: list[int],
    cin: int,
    borrow: int | None = None,
) -> list[GateOp]:
    """In-place two's-complement ripple-carry subtractor: ``b_reg <- (b - a) mod 2^k``.

    Computes ``b + (~a) + 1 = 2^k + (b - a)`` using ``cdkm_add`` with ``cin``
    temporarily toggled to ``|1>`` and ``a_reg`` temporarily X-masked.

    Preserves ``a_reg`` and ``cin`` (assuming ``cin`` starts in ``|0>``).
    If ``borrow`` is provided, XORs the true borrow bit into ``borrow``:
        - ``borrow`` flips to ``|1>`` (from ``|0>``) iff ``b < a``.
        - ``borrow`` stays ``|0>`` iff ``b >= a``.
    """
    if len(a_reg) != len(b_reg):
        raise ValueError(f"Register lengths must match: {len(a_reg)} vs {len(b_reg)}")
    k = len(a_reg)
    if k == 0:
        return []
    ops: list[GateOp] = []
    ops.append(("x", (cin,)))
    for qbit in a_reg:
        ops.append(("x", (qbit,)))
    ops.extend(cdkm_add(a_reg, b_reg, cin, cout=borrow))
    if borrow is not None:
        ops.append(("x", (borrow,)))
    for qbit in a_reg:
        ops.append(("x", (qbit,)))
    ops.append(("x", (cin,)))
    return ops


def rev_mod_add_ancilla_count(m: int) -> int:
    """Return exact ancilla count required by :func:`rev_mod_add` for width ``m``."""
    return m + 4


def rev_mod_add(
    a_reg: list[int],
    b_reg: list[int],
    q: int,
    ancillas: list[int],
) -> list[GateOp]:
    """In-place reversible modular adder: ``b_reg <- (a + b) mod q``.

    Assumes ``0 <= a, b < q < 2^m`` where ``m = len(a_reg) == len(b_reg)``.
    Preserves ``a_reg`` and uncomputes all ``m + 4`` ancillas back to ``|0>``:
        - ``ancillas[0]``: ``cin`` (carry-in)
        - ``ancillas[1]``: ``ov`` (overflow bit paired with ``b_reg``)
        - ``ancillas[2]``: ``flag`` (tracks ``a + b < q``)
        - ``ancillas[3]``: ``pad`` (high zero bit paired with ``a_reg``/``q_reg``)
        - ``ancillas[4 : 4 + m]``: ``q_reg`` (temporary ``q`` register)

    Clean flag uncomputation proof (for all ``0 <= a, b < q < 2^m``):
        Let ``r = (a + b) mod q``.
        - If ``a + b < q`` (``flag == 1``): ``r = a + b >= a``, so
          ``borrow(r - a) == 0`` and ``flag ^ 0 ^ 1 == 0``.
        - If ``a + b >= q`` (``flag == 0``): ``r = a + b - q < a`` (since ``b < q``),
          so ``borrow(r - a) == 1`` and ``flag ^ 1 ^ 1 == 0``.
    """
    m = len(a_reg)
    if len(b_reg) != m:
        raise ValueError(f"a_reg ({m}) and b_reg ({len(b_reg)}) must have equal length")
    needed = rev_mod_add_ancilla_count(m)
    if len(ancillas) < needed:
        raise ValueError(f"Expected at least {needed} ancillas, got {len(ancillas)}")
    if q <= 0 or q >= (1 << m):
        raise ValueError(f"Modulus q={q} must satisfy 0 < q < 2^{m}")

    cin, ov, flag, pad = ancillas[0], ancillas[1], ancillas[2], ancillas[3]
    q_reg = ancillas[4 : 4 + m]

    a_ext = a_reg + [pad]
    b_ext = b_reg + [ov]
    q_ext = q_reg + [pad]

    ops: list[GateOp] = []
    # 1. b_ext <- a + b (fits in m+1 bits since a + b < 2q < 2^(m+1))
    ops.extend(cdkm_add(a_ext, b_ext, cin))
    # 2. Subtract q; flag = 1 iff a + b < q
    ops.extend(_load_constant(q, q_reg))
    ops.extend(cdkm_sub(q_ext, b_ext, cin, borrow=flag))
    # 3. Conditionally add q back when flag == 1
    ops.extend(_load_constant(q, q_reg))
    ops.extend(_load_constant(q, q_reg, control=flag))
    ops.extend(cdkm_add(q_ext, b_ext, cin))
    ops.extend(_load_constant(q, q_reg, control=flag))
    # 4. Uncompute flag using preserved a_reg, then restore b_ext to r
    ops.extend(cdkm_sub(a_ext, b_ext, cin, borrow=flag))
    ops.append(("x", (flag,)))
    ops.extend(cdkm_add(a_ext, b_ext, cin))
    return ops


def rev_mod_mul_ancilla_count(m: int) -> int:
    """Return exact ancilla count required by :func:`rev_mod_mul` for width ``m``.

    Layout: ``masked`` (``m``) + ``acc_levels`` (``m * m``) + ``add_anc`` (``m + 4``)
    = ``m^2 + 2*m + 4`` ancillas.
    """
    return m * m + 2 * m + 4


def rev_mod_mul(
    a_reg: list[int],
    b_reg: list[int],
    out_reg: list[int],
    q: int,
    ancillas: list[int],
) -> list[GateOp]:
    """Reversible schoolbook modular multiplier: ``out_reg <- (out + a * b) mod q``.

    Uses a non-aliased doubling chain ``acc[k] = (2^k * a) mod q`` and controlled
    copies into ``masked`` followed by :func:`rev_mod_add`. Uncomputes all
    ``m^2 + 2*m + 4`` ancillas back to ``|0>`` in reverse order.
    """
    m = len(a_reg)
    if len(b_reg) != m or len(out_reg) != m:
        raise ValueError("a_reg, b_reg, and out_reg must all have length m")
    needed = rev_mod_mul_ancilla_count(m)
    if len(ancillas) < needed:
        raise ValueError(f"Expected at least {needed} ancillas, got {len(ancillas)}")
    if q <= 0 or q >= (1 << m):
        raise ValueError(f"Modulus q={q} must satisfy 0 < q < 2^{m}")

    masked = ancillas[:m]
    acc_levels = [ancillas[m + k * m : m + (k + 1) * m] for k in range(m)]
    add_anc = ancillas[m + m * m : needed]

    compute_chain: list[GateOp] = []
    # acc[0] <- a
    for j in range(m):
        compute_chain.append(("cx", (a_reg[j], acc_levels[0][j])))
    # acc[k] <- (2 * acc[k-1]) mod q without aliasing
    for k in range(1, m):
        prev_acc = acc_levels[k - 1]
        cur_acc = acc_levels[k]
        for j in range(m):
            compute_chain.append(("cx", (prev_acc[j], masked[j])))
            compute_chain.append(("cx", (prev_acc[j], cur_acc[j])))
        compute_chain.extend(rev_mod_add(masked, cur_acc, q, add_anc))
        for j in range(m):
            compute_chain.append(("cx", (prev_acc[j], masked[j])))

    ops: list[GateOp] = []
    ops.extend(compute_chain)

    # Accumulate sum_i b[i] * (2^i * a mod q) mod q into out_reg
    for i in range(m):
        cur_acc = acc_levels[i]
        for j in range(m):
            ops.append(("ccx", (b_reg[i], cur_acc[j], masked[j])))
        ops.extend(rev_mod_add(masked, out_reg, q, add_anc))
        for j in range(m):
            ops.append(("ccx", (b_reg[i], cur_acc[j], masked[j])))

    # Uncompute doubling chain cleanly back to |0>
    ops.extend(_inverse_ops(compute_chain))
    return ops


def _add_shifted_const(
    ctrl_reg: list[int],
    const_val: int,
    dst_reg: list[int],
    buf_reg: list[int],
    cin: int,
) -> list[GateOp]:
    """Reversibly execute ``dst_reg <- (dst_reg + ctrl_reg * const_val) mod 2^W``.

    Uses ``buf_reg`` (same width as ``dst_reg``, starts and ends in ``|0>``).
    """
    width = len(dst_reg)
    if len(buf_reg) != width:
        raise ValueError("buf_reg and dst_reg must have equal length")
    ops: list[GateOp] = []
    mask = (1 << width) - 1
    for i, cbit in enumerate(ctrl_reg):
        shifted = (const_val << i) & mask
        if shifted == 0:
            continue
        ops.extend(_load_constant(shifted, buf_reg, control=cbit))
        ops.extend(cdkm_add(buf_reg, dst_reg, cin))
        ops.extend(_load_constant(shifted, buf_reg, control=cbit))
    return ops


def _mul_reg_into(
    a_reg: list[int],
    b_reg: list[int],
    dst_reg: list[int],
    buf_reg: list[int],
    cin: int,
) -> list[GateOp]:
    """Reversibly execute ``dst_reg <- (dst_reg + a_reg * b_reg) mod 2^W``.

    Uses ``buf_reg`` (same width as ``dst_reg``, starts and ends in ``|0>``).
    """
    width = len(dst_reg)
    if len(buf_reg) != width:
        raise ValueError("buf_reg and dst_reg must have equal length")
    ops: list[GateOp] = []
    for i, bbit in enumerate(b_reg):
        for j, abit in enumerate(a_reg):
            if i + j < width:
                ops.append(("ccx", (bbit, abit, buf_reg[i + j])))
        ops.extend(cdkm_add(buf_reg, dst_reg, cin))
        for j, abit in enumerate(a_reg):
            if i + j < width:
                ops.append(("ccx", (bbit, abit, buf_reg[i + j])))
    return ops


class MontgomeryReduction:
    """Montgomery modular reduction (``estimate()`` + Bennett gate-level REDC)."""

    @staticmethod
    def gate_level_layout(params: NTTParams) -> dict[str, object]:
        """Return register layout for :meth:`build_gate_level`."""
        m = params.q.bit_length()
        r_bits = 16 if (params.n == 256 and params.q == 3329) else m
        t_width = 2 * m + 1
        sum_width = r_bits + m + 1
        idx = 0

        def alloc(k: int) -> list[int]:
            nonlocal idx
            reg = list(range(idx, idx + k))
            idx += k
            return reg

        a_reg = alloc(m)
        b_reg = alloc(m)
        result_reg = alloc(m)
        t_reg = alloc(t_width)
        m_red_reg = alloc(r_bits)
        t_sum_reg = alloc(sum_width)
        buf_reg = alloc(sum_width)
        q_reg = alloc(m + 1)
        cin = alloc(1)[0]
        flag = alloc(1)[0]
        return {
            "m": m,
            "r_bits": r_bits,
            "r_val": 1 << r_bits,
            "a_reg": a_reg,
            "b_reg": b_reg,
            "result_reg": result_reg,
            "t_reg": t_reg,
            "m_red_reg": m_red_reg,
            "t_sum_reg": t_sum_reg,
            "buf_reg": buf_reg,
            "q_reg": q_reg,
            "cin": cin,
            "flag": flag,
            "ancillas": t_reg + m_red_reg + t_sum_reg + buf_reg + q_reg + [cin, flag],
            "num_qubits": idx,
        }

    @staticmethod
    def build_gate_level(params: NTTParams) -> list[GateOp]:
        """Build reversible bit-level Montgomery REDC via Bennett uncomputation.

        Computes ``result_reg <- (a * b * R^{-1}) mod q`` matching
        :func:`classical.montgomery_mul` with ``R = 2^16`` for ML-KEM
        (``n=256, q=3329``) and ``R = 2^q.bit_length()`` for toy params.
        All ancillas and intermediate registers return to ``|0>``.
        """
        lay = MontgomeryReduction.gate_level_layout(params)
        m: int = lay["m"]  # type: ignore[assignment]
        r_bits: int = lay["r_bits"]  # type: ignore[assignment]
        r_val: int = lay["r_val"]  # type: ignore[assignment]
        a_reg: list[int] = lay["a_reg"]  # type: ignore[assignment]
        b_reg: list[int] = lay["b_reg"]  # type: ignore[assignment]
        result_reg: list[int] = lay["result_reg"]  # type: ignore[assignment]
        t_reg: list[int] = lay["t_reg"]  # type: ignore[assignment]
        m_red_reg: list[int] = lay["m_red_reg"]  # type: ignore[assignment]
        t_sum_reg: list[int] = lay["t_sum_reg"]  # type: ignore[assignment]
        buf_reg: list[int] = lay["buf_reg"]  # type: ignore[assignment]
        q_reg: list[int] = lay["q_reg"]  # type: ignore[assignment]
        cin: int = lay["cin"]  # type: ignore[assignment]
        flag: int = lay["flag"]  # type: ignore[assignment]

        q_inv = (-pow(params.q, -1, r_val)) % r_val
        t_width = len(t_reg)
        compute: list[GateOp] = []
        # 1. t = a * b
        compute.extend(_mul_reg_into(a_reg, b_reg, t_reg, buf_reg[:t_width], cin))
        # 2. m_red = ((t % R) * q_inv) % R
        compute.extend(
            _add_shifted_const(t_reg[:r_bits], q_inv, m_red_reg, buf_reg[:r_bits], cin)
        )
        # 3. t_sum = t + m_red * q
        for i, tbit in enumerate(t_reg):
            compute.append(("cx", (tbit, t_sum_reg[i])))
        compute.extend(_add_shifted_const(m_red_reg, params.q, t_sum_reg, buf_reg, cin))
        # 4. u = t_sum >> r_bits; conditional subtract q
        u_ext = t_sum_reg[r_bits : r_bits + m + 1]
        compute.extend(_load_constant(params.q, q_reg))
        compute.extend(cdkm_sub(q_reg, u_ext, cin, borrow=flag))
        compute.extend(_load_constant(params.q, q_reg))
        compute.extend(_load_constant(params.q, q_reg, control=flag))
        compute.extend(cdkm_add(q_reg, u_ext, cin))
        compute.extend(_load_constant(params.q, q_reg, control=flag))

        ops: list[GateOp] = []
        ops.extend(compute)
        # Copy result into clean output register, then uncompute everything
        for i in range(m):
            ops.append(("cx", (u_ext[i], result_reg[i])))
        ops.extend(_inverse_ops(compute))
        return ops

    @staticmethod
    def estimate(params: NTTParams) -> ResourceEstimate:
        """Estimate gate counts for generic ``m``-bit Montgomery reduction.

        Formula source: Song et al. 2023, Appl. Sci. 13(18), 10373.
        Uses generic ``m = max(params.bit_width, params.q.bit_length())`` and
        unancilla Toffoli decomposition (7 T gates, T-depth 3; Amy et al. 2013
        / Selinger 2013).
        """
        m = _effective_bit_width(params)
        toffoli = 2 * m * m + 3 * m
        t_count = TOFFOLI_T_COUNT * toffoli
        t_depth = TOFFOLI_T_DEPTH * toffoli
        cnot = 4 * m * m + 6 * m
        ancilla = 2 * m + 1
        logical = 2 * m + ancilla
        depth = 8 * m * m + 10 * m
        return ResourceEstimate.from_gate_counts(
            primitive="MontgomeryReduction",
            algorithm=f"n={params.n},q={params.q}",
            logical_qubits=logical,
            toffoli_count=toffoli,
            t_count=t_count,
            t_depth=t_depth,
            cnot_count=cnot,
            ancilla_qubits=ancilla,
            depth=depth,
            notes=(
                f"Generic m={m} (not q-tuned); unancilla Toffoli=7T/T-depth 3; "
                "t_depth is sequential upper bound. "
                "Ref: Song et al. 2023, Appl. Sci. 13(18), 10373."
            ),
        )


class BarrettReduction:
    """Barrett modular reduction (``estimate()`` + Bennett gate-level reduction)."""

    @staticmethod
    def gate_level_layout(params: NTTParams) -> dict[str, object]:
        """Return register layout for :meth:`build_gate_level`."""
        k = params.q.bit_length()
        a_width = 2 * k
        prod_width = 4 * k + 1
        r_width = 2 * k + 1
        idx = 0

        def alloc(width: int) -> list[int]:
            nonlocal idx
            reg = list(range(idx, idx + width))
            idx += width
            return reg

        a_reg = alloc(a_width)
        result_reg = alloc(k)
        prod_reg = alloc(prod_width)
        qq_reg = alloc(r_width)
        r_reg = alloc(r_width)
        buf_reg = alloc(prod_width)
        q_ext = alloc(r_width)
        cin = alloc(1)[0]
        flag1 = alloc(1)[0]
        flag2 = alloc(1)[0]
        return {
            "k": k,
            "a_reg": a_reg,
            "result_reg": result_reg,
            "prod_reg": prod_reg,
            "qq_reg": qq_reg,
            "r_reg": r_reg,
            "buf_reg": buf_reg,
            "q_ext": q_ext,
            "cin": cin,
            "flag1": flag1,
            "flag2": flag2,
            "ancillas": prod_reg + qq_reg + r_reg + buf_reg + q_ext + [cin, flag1, flag2],
            "num_qubits": idx,
        }

    @staticmethod
    def build_gate_level(params: NTTParams) -> list[GateOp]:
        """Build reversible bit-level Barrett reduction via Bennett uncomputation.

        Computes ``result_reg <- a mod q`` for ``0 <= a < q^2`` matching
        :func:`classical.barrett_reduce` with ``k = q.bit_length()`` and
        ``mu = floor(4^k / q)``. All ancillas return to ``|0>``.
        """
        lay = BarrettReduction.gate_level_layout(params)
        k: int = lay["k"]  # type: ignore[assignment]
        a_reg: list[int] = lay["a_reg"]  # type: ignore[assignment]
        result_reg: list[int] = lay["result_reg"]  # type: ignore[assignment]
        prod_reg: list[int] = lay["prod_reg"]  # type: ignore[assignment]
        qq_reg: list[int] = lay["qq_reg"]  # type: ignore[assignment]
        r_reg: list[int] = lay["r_reg"]  # type: ignore[assignment]
        buf_reg: list[int] = lay["buf_reg"]  # type: ignore[assignment]
        q_ext: list[int] = lay["q_ext"]  # type: ignore[assignment]
        cin: int = lay["cin"]  # type: ignore[assignment]
        flag1: int = lay["flag1"]  # type: ignore[assignment]
        flag2: int = lay["flag2"]  # type: ignore[assignment]

        mu = (1 << (2 * k)) // params.q
        r_width = len(r_reg)

        compute: list[GateOp] = []
        # 1. prod = a * mu
        compute.extend(_add_shifted_const(a_reg, mu, prod_reg, buf_reg, cin))
        # 2. q_hat = prod >> (2*k); qq = q_hat * q
        q_hat = prod_reg[2 * k : 2 * k + k + 1]
        compute.extend(_add_shifted_const(q_hat, params.q, qq_reg, buf_reg[:r_width], cin))
        # 3. r = a - qq (guaranteed 0 <= r < 3*q for 0 <= a < 4^k)
        for i, abit in enumerate(a_reg):
            compute.append(("cx", (abit, r_reg[i])))
        compute.extend(cdkm_sub(qq_reg, r_reg, cin))
        # 4. Up to two conditional subtract-q steps
        for flg in (flag1, flag2):
            compute.extend(_load_constant(params.q, q_ext))
            compute.extend(cdkm_sub(q_ext, r_reg, cin, borrow=flg))
            compute.extend(_load_constant(params.q, q_ext))
            compute.extend(_load_constant(params.q, q_ext, control=flg))
            compute.extend(cdkm_add(q_ext, r_reg, cin))
            compute.extend(_load_constant(params.q, q_ext, control=flg))

        ops: list[GateOp] = []
        ops.extend(compute)
        # Copy result into clean output register, then uncompute everything
        for i in range(k):
            ops.append(("cx", (r_reg[i], result_reg[i])))
        ops.extend(_inverse_ops(compute))
        return ops

    @staticmethod
    def estimate(params: NTTParams) -> ResourceEstimate:
        """Estimate gate counts for generic ``m``-bit Barrett reduction.

        Formula source: Song et al. 2023, Appl. Sci. 13(18), 10373.
        Uses generic ``m = max(params.bit_width, params.q.bit_length())`` and
        unancilla Toffoli decomposition (7 T gates, T-depth 3; Amy et al. 2013
        / Selinger 2013).
        """
        m = _effective_bit_width(params)
        toffoli = 2 * m * m + 4 * m
        t_count = TOFFOLI_T_COUNT * toffoli
        t_depth = TOFFOLI_T_DEPTH * toffoli
        cnot = 4 * m * m + 8 * m
        ancilla = 2 * m + 2
        logical = 2 * m + ancilla
        depth = 9 * m * m + 12 * m
        return ResourceEstimate.from_gate_counts(
            primitive="BarrettReduction",
            algorithm=f"n={params.n},q={params.q}",
            logical_qubits=logical,
            toffoli_count=toffoli,
            t_count=t_count,
            t_depth=t_depth,
            cnot_count=cnot,
            ancilla_qubits=ancilla,
            depth=depth,
            notes=(
                f"Generic m={m} (not q-tuned); unancilla Toffoli=7T/T-depth 3; "
                "t_depth is sequential upper bound. "
                "Ref: Song et al. 2023, Appl. Sci. 13(18), 10373."
            ),
        )
