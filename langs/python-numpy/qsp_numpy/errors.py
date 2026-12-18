"""Exception types for the QSP package (spec: core/spec/algorithm.md, "Outcomes")."""

from __future__ import annotations


class QSPError(Exception):
    """Base class for every error raised by this package."""


class InvalidInputError(QSPError, ValueError):
    """N is not an integer >= 2 (spec outcome `invalid`)."""


class FactorizationFailedError(QSPError, ArithmeticError):
    """N is composite but the sieve could not split it (spec outcome `failed`).

    Raised when stage 3 runs out of candidates before finding enough smooth
    relations, or when no dependency in stage 5 yields a non-trivial gcd.
    The C# reference crashes (or never terminates) in these situations.
    """
