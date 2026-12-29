"""Parameter dataclasses and NIST PQC presets for quantum NTT."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NTTParams:
    """Parameters describing a Number Theoretic Transform instance.

    Attributes:
        n: Transform length (must be a power of two).
        q: Prime modulus (must satisfy ``q > 2``).
        bit_width: Toy-circuit register bit width (must be 4, 8, or 12).
    """

    n: int
    q: int
    bit_width: int = 4

    def __post_init__(self) -> None:
        if self.n < 1 or (self.n & (self.n - 1)) != 0:
            raise ValueError(f"n must be a positive power of two, got {self.n}")
        if self.q <= 2:
            raise ValueError(f"q must be > 2, got {self.q}")
        if self.bit_width not in {4, 8, 12}:
            raise ValueError(f"bit_width must be 4, 8, or 12, got {self.bit_width}")

    @classmethod
    def ml_kem(cls) -> NTTParams:
        """Return generic ML-KEM (FIPS 203) NTT parameters: n=256, q=3329.

        Note: Uses ``bit_width=4`` for backward compatibility with v0.1.0 tests
        and the generic 8-layer radix-2 estimator. For the exact FIPS 203 §4.3
        incomplete 7-layer NTT estimator, use :meth:`ml_kem_fips203`.
        """
        return cls(n=256, q=3329, bit_width=4)

    @classmethod
    def ml_kem_fips203(cls) -> NTTParams:
        """Return exact ML-KEM (FIPS 203 §4.3) NTT parameters: n=256, q=3329, m=12.

        Models the FIPS 203 §4.3 incomplete NTT specification:
            - 7-layer incomplete NTT (not full 8-layer radix-2)
            - Bit-reversed / zeta-indexed ordering
            - 128 butterflies per layer × 7 layers = 896 butterflies
            - Fixed Montgomery parameter R = 2^16 (not generic 2^m)
        """
        return cls(n=256, q=3329, bit_width=12)

    @classmethod
    def ml_dsa(cls) -> NTTParams:
        """Return ML-DSA (FIPS 204) NTT parameters: n=256, q=8380417."""
        return cls(n=256, q=8380417, bit_width=4)
