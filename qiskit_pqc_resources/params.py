"""Parameter dataclasses and NIST PQC presets for quantum NTT."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NTTParams:
    """Parameters describing a Number Theoretic Transform instance.

    Attributes:
        n: Transform length (must be a power of two).
        q: Prime modulus (must satisfy ``q > 2``).
        bit_width: Toy-circuit register bit width (must be 4 or 8).
    """

    n: int
    q: int
    bit_width: int = 4

    def __post_init__(self) -> None:
        if self.n < 1 or (self.n & (self.n - 1)) != 0:
            raise ValueError(f"n must be a positive power of two, got {self.n}")
        if self.q <= 2:
            raise ValueError(f"q must be > 2, got {self.q}")
        if self.bit_width not in {4, 8}:
            raise ValueError(f"bit_width must be 4 or 8, got {self.bit_width}")

    @classmethod
    def ml_kem(cls) -> NTTParams:
        """Return ML-KEM (FIPS 203) NTT parameters: n=256, q=3329."""
        return cls(n=256, q=3329, bit_width=4)

    @classmethod
    def ml_dsa(cls) -> NTTParams:
        """Return ML-DSA (FIPS 204) NTT parameters: n=256, q=8380417."""
        return cls(n=256, q=8380417, bit_width=4)
