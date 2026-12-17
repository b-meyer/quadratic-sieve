# QSP — Python

Stdlib-only Python (3.11+, developed on 3.13) implementation of the Quadratic Sieve
specified in [`core/spec/algorithm.md`](../../core/spec/algorithm.md) (spec_version 1).
Python `int` is arbitrary precision, so one factorizer replaces the C#
`UInt64Factorizer` + `BigIntegerFactorizer` pair.

## Layout

```
qsp/
  factorizer.py   stages 1-7 as small functions + QuadraticSieveFactorizer (guards, orchestration)
  gf2.py          stages 4-5: parity matrix, RREF over GF(2) (rows are int bitsets), null-space enumeration
  primes.py       PrimeSource protocol, InMemory / Sieve-of-Eratosthenes sources, first_primes
  intmath.py      isqrt, perfect-square test, Miller-Rabin, enumerate_to
  types.py        GodelRelation, Factorization
  errors.py       InvalidInputError, FactorizationFailedError
  cli.py          python3 -m qsp  (contract: core/spec/cli.md)
tests/test_qsp.py unittest suite; loads core/vectors/*.json directly (no duplicated data)
```

## Use

```python
from qsp import factor
factor(7944981602881637).factors   # (84636077, 93872281)
factor(97).is_trivial              # True: prime -> (1, 97)
```

```
cd langs/python
python3 -m qsp 10403                      # {"n": "10403", "status": "factored", "p": "101", "q": "103", "elapsed_ms": 0.2}
echo 14351 | python3 -m qsp
```

Errors: `InvalidInputError` (n not an int >= 2), `FactorizationFailedError` (composite that
the sieve cannot split). Primes return `Factorization(n, 1, n)`.

## Test

From the repository root:

```
python3 -m unittest discover -s langs/python/tests -v            # fast vectors (~1 s)
QSP_TIER=all python3 -m unittest discover -s langs/python/tests  # + standard vectors (~10 s)
python3 core/verify.py --lang python --tier all                  # CLI conformance + timings
```

## Notes on fidelity

- Same factor base (first B primes), same relation order (k from isqrt N), same RREF and
  dependency enumeration order as the C# reference, so results match it on every input where
  it terminates correctly.
- Smoothness is tested with a few C-level `gcd`s against the factor-base product instead of
  trial division by every prime (same relation set, ~6x faster in CPython).
- Differences from the reference (see the spec's "Reference deviations"): guards for
  invalid / prime / even / square inputs, `r = 0` candidates skipped, and a
  64-bit-safe dependency counter (C# `1 << Nullity` overflows at nullity >= 31, which makes
  it return `(1, N)` for e.g. `3000001570000187`).
- Not ported: the SQL Server prime source (C#-only; the `PrimeSource` protocol is the extension point).

## Baseline timings

See the table in the root [README](../../README.md#implementations).
