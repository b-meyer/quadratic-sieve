# QSP — Python

Stdlib-only Python (3.11+, developed on 3.13) implementation of the Quadratic Sieve
specified in [`core/spec/algorithm.md`](../../core/spec/algorithm.md) (spec_version 2).
Python `int` is arbitrary precision, so one factorizer replaces the C#
`UInt64Factorizer` + `BigIntegerFactorizer` pair.

## Layout

```
qsp/
  factorizer.py   QuadraticSieveFactorizer (v2 guards + orchestration) and the v1 reference stage functions core/trace.py replays
  sieve.py        spec v2 stages 1-7: Legendre factor base, Tonelli-Shanks roots, log-sieve, online dependencies, adaptive bound
  gf2.py          stages 4-5: IncrementalBasis (bit-packed, online null space) + the v1 RREF helpers used by the tracer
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

## Notes on the algorithm (spec v2)

- Guards in spec order: invalid, Miller-Rabin prime, even, trial division by primes < 100, perfect square.
- Factor base = primes <= B with (N/p) = 1, one Tonelli-Shanks root each; log-sieve over blocks of
  1024..32768 positions, exact smoothness check on hits only.
- GF(2): relation parity vectors are Python ints; `gf2.IncrementalBasis` reports each null-space
  basis vector the moment it appears. Basis vectors are tested first, then pair/triple XORs; there is
  no `1 << nullity`, so any nullity (>= 31 included) works.
- Adaptive fallback: when the candidate budget runs out the bound B doubles (at most 10 times).
- `factorizer.py` still carries the v1 stage functions (Goedel scan, RREF enumeration) because
  `core/trace.py` replays them for the Algorithm page; `metrics/traces.json` is unaffected.
- Not ported: the SQL Server prime source (C#-only; the `PrimeSource` protocol is the extension point).

## Baseline timings

See the table in the root [README](../../README.md#implementations).
