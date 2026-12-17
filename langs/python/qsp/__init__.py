"""QSP — Quadratic Sieve factorization (Python implementation of core/spec/algorithm.md)."""

from .errors import FactorizationFailedError, InvalidInputError, QSPError
from .factorizer import QuadraticSieveFactorizer, factor
from .primes import (
    InMemoryPrimeSource,
    PrimeSource,
    SieveOfEratosthenesPrimeSource,
    first_primes,
)
from .types import Factorization, GodelRelation

SPEC_VERSION = 3

__all__ = [
    "SPEC_VERSION",
    "Factorization",
    "FactorizationFailedError",
    "GodelRelation",
    "InMemoryPrimeSource",
    "InvalidInputError",
    "PrimeSource",
    "QSPError",
    "QuadraticSieveFactorizer",
    "SieveOfEratosthenesPrimeSource",
    "factor",
    "first_primes",
]
