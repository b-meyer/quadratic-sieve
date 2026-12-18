# QSP — Python (NumPy)

Vectorized NumPy implementation of the Quadratic Sieve specified in
[`core/spec/algorithm.md`](../../core/spec/algorithm.md) (Spec v3: SIQS + 1LP + byte sieve + small-prime skipping).

Separate target from the pure-stdlib [`langs/python`](../python/README.md) implementation,
measuring how far NumPy vectorization closes the gap to PyPy and .NET while maintaining
100% 7-counter parity (`B`, `fb_size`, `relations`, `deps_tried`, `partial_relations`,
`combined_relations`, `polys`).

## What is Vectorized
- **uint8 log-sieve (`np.ndarray`):** preallocated `np.uint8` accumulator with strided slice
  updates (`acc[r::p] += lp`), batched `np.add.at` for large primes, and SIMD `np.flatnonzero(acc >= threshold)`.
- **Contini Gray-code root updates:** in-place vectorized `np.int64` modular additions/subtractions
  across all active factor-base primes in a single NumPy pass (`np.subtract`/`np.add` with `out=` and `where=`).
- **SIQS `A`-polynomial initialization:** vectorized `soln1`, `soln2`, and `b_ainv` table construction.
- **Sieve of Eratosthenes:** NumPy boolean array sieve for `primes_upto`.

## Run & Test

```bash
/usr/bin/python3.13 -m qsp_numpy 7944981600001
/usr/bin/python3.13 -m unittest discover -s tests
```
