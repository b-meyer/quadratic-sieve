---
spec_version: 1
reference: langs/csharp (UInt64Factorizer, BigIntegerFactorizer)
---

# Quadratic Sieve — Abstracted Algorithm (spec_version 1)

Language-agnostic specification shared by every implementation under `langs/`.
It describes *what* each stage computes and the invariants that must hold. The C#
project in `langs/csharp` is the reference; where this spec says "reference
behaviour" it means what that code does today. Changing any stage means bumping
`spec_version`, updating every `langs/<lang>` and, if inputs change,
`../vectors/*.json`, in the same commit.

## 1. Contract

| | |
|---|---|
| **Input** | `N`: an arbitrary-precision integer. Intended domain: a semiprime `N = p·q`, `p`, `q` prime (the C# `UInt64Factorizer` additionally requires `N < 2^64`). |
| **Output** | A pair `(p, q)` of integers with `p · q == N`. |
| **Outcomes** | `factored`: `1 < p < N` and `1 < q < N`. `prime`: no non-trivial factor exists; result is `(1, N)`. `invalid`: input is not an integer ≥ 2; the implementation signals an error. `failed`: `N` is composite but the sieve found no split; the implementation signals an error. |
| **Order** | `(p, q)` and `(q, p)` are equally valid. Compare as sets. |
| **State** | Pure function of `N`; no randomness; no I/O. |

### Prime-source abstraction

`IPrimeSource` (C#) / `PrimeSource` (Python): `GetPrimes(digitCount)` returns the
primes whose decimal representation has exactly `digitCount` digits. Reference
implementations: in-memory list, Sieve of Eratosthenes (default upper bound
10,000,000), SQL Server (`udf_Primes`, C# only, optional).

In the reference the prime source is **not** consumed by the factorizers: their
factor base is "the first `B` primes" (stage 2). Prime sources exist to
*generate semiprime inputs* (e.g. multiply two 8-digit primes) for samples,
benchmarks and tests. A port needs the interface and at least the in-memory and
sieve sources; database sources are optional.

## 2. Preconditions (guards, run before stage 1)

The reference has no guards; its behaviour on the inputs below is a crash or a
non-terminating loop (see "Reference deviations"). Ports apply these in order. For
odd, non-square semiprimes — the domain the reference supports — they are no-ops, so
results match the reference exactly.

1. `N` not an integer, or `N < 2` → outcome `invalid`.
2. `N` prime (deterministic Miller–Rabin below ~3.3·10^24, probabilistic with fixed
   bases above) → outcome `prime`, result `(1, N)`.
3. `N` even → `(2, N/2)`.
4. `N` a perfect square → `(√N, √N)`.

## 3. The seven stages

Notation: `isqrt` = floor integer square root; all arithmetic is exact
(arbitrary precision) except the real-valued bound in stage 1.

1. **Smoothness bound `B`.**
   `B = trunc( 1.25 · ( e^{ √( ln N · ln ln N ) } )^{ √2 / 4 } )`
   using IEEE double arithmetic. `M = B + 1` is the number of relations to collect.
   (e.g. `N=10403 → B=6`, `N=7944981602881637 → B=72`.)

2. **Factor base.** `FB[0..B-1]` = the first `B` primes (2, 3, 5, 7, …).
   *No* quadratic-residue filtering in v1 (so many base primes are never used).

3. **Sieve for smooth (Gödel) relations.**
   For `k = isqrt(N), isqrt(N)+1, …` while `k < N` and fewer than `M` relations:
   `r = k² mod N`. If `r` factors completely over `FB`, record the relation
   `(k, r, e)` where `e[i]` is the exponent of `FB[i]` in `r`
   (`r = Π FB[i]^e[i]`; `e` is the Gödel encoding of `r`). Candidates with `r = 0`
   are skipped; `r = 1` is a valid relation with an all-zero vector.
   Candidates are visited in increasing `k`; relation order = discovery order.
   If `k` reaches `N` with fewer than `M` relations → outcome `failed`.
   *How* smoothness is tested (trial division, gcd tricks, a real sieve) is free as
   long as the relation set is identical.

4. **Parity matrix.** Matrix `A` with `B` rows (one per factor-base prime) and
   `M` columns (one per relation): `A[i][j] = e_j[i] mod 2`.

5. **GF(2) linear algebra.**
   a. Reduce `A` to reduced row echelon form over GF(2): pivots are chosen
      left-to-right by column, taking the first row at or below the current row
      with a 1 in that column (row swap), then clearing that column in *all* other
      rows. Pivot columns, in increasing order, correspond to pivot rows in order.
   b. Free columns = non-pivot columns; `nullity = M − rank ≥ 1`.
   c. Enumerate dependencies `i = 1 … 2^nullity − 1`. Bit 0 of `i` is the value of the
      **last** free column, bit 1 the second-to-last, and so on. Each pivot column's
      value is the parity of (its pivot row AND the free-column assignment).
      The resulting 0/1 vector over the `M` relations is a *dependency* `S`: the
      selected relations' exponent vectors sum to an even vector.
   Dependencies are tried in that order; stages 6–7 run for each until one succeeds.
   (Enumeration uses arbitrary-width counters: do **not** use a 32-bit `1 << nullity`.)

6. **Congruence of squares.** For a dependency `S`:
   `X = Π_{j∈S} k_j`, `Y = √( Π_{j∈S} r_j )` (exact; equals
   `Π FB[i]^{(Σ_{j∈S} e_j[i]) / 2}`). Either value may be reduced mod `N`.
   Invariant: `X² ≡ Y² (mod N)`.

7. **Extract a factor.**
   `P = gcd(|X − Y|, N)`, `Q = gcd(X + Y, N)`. If `P ∉ {1, N}` return `(P, N/P)`;
   else if `Q ∉ {1, N}` return `(N/Q, Q)`; else take the next dependency. If the
   dependencies are exhausted: outcome `failed` (the C# reference returns `(1, N)`).

## 4. Invariants (every implementation)

- `p · q == N` exactly.
- `factored` ⇒ `1 < p < N` and `1 < q < N`.
- Stage 6: every dependency has even exponent totals; `X² ≡ Y² (mod N)`.
- Stage 3: every relation satisfies `k² ≡ r (mod N)` and `r = Π FB[i]^e[i]`.
- Stage 5: every enumerated dependency is non-zero and lies in the null space of `A`.
- Determinism: same `N` ⇒ same result (including factor order within one implementation).
- Pass every entry of `../vectors/semiprimes.json` and `../vectors/isqrt.json`
  (a vector's `known_failures` lists documented exceptions per language).

## 5. Edge-case behaviour

| Input | Required outcome | Reference (C#) behaviour |
|---|---|---|
| `N < 2`, non-integer text | `invalid` | n/a (typed input); `2`: IndexOutOfRange |
| prime | `prime`, `(1, N)` | returns `(1,N)`/`(N,1)` (small cases only), else unreliable |
| even composite | non-trivial split, `2` first | hangs (`4`, `100`) or works by luck (`6`) |
| perfect square | `(√N, √N)` | hangs (`r = 0` loops forever in trial division) |
| odd non-square non-semiprime | split if the sieve finds one, else `failed` | unspecified |
| `N` huge | correct, only slower | `UInt64Factorizer`: `N < 2^64` only; `k·k` wraps once `k > 2^32` |
| cancellation / limits | none in v1 (runs to completion) | none |

### Reference deviations (documented, not fixed in C#)

- `1 << Nullity` is a 32-bit shift: `nullity ≥ 31` makes the dependency loop run
  zero (or few) times, so the C# result is `(1, N)` for e.g. `3000001570000187`
  and `140739635773439`. Recorded as `known_failures.csharp` in the vectors.
- RREF indexes row `B` when the matrix has full row rank with pivots exactly in the
  first `B` columns → IndexOutOfRange (rare; found by inspection, not reproduced).
- `r = 0` candidates (perfect squares, some non-squarefree `N`) never terminate.
- Sieve exhausting `k < N` leaves null relations → NullReferenceException.
- The C# README mentions passing a prime source to the factorizer constructors; the
  code has no such constructor.

## 6. Command line contract

Every language exposes the CLI in [`cli.md`](cli.md) so `core/verify.py` can test it.

## 7. Porting checklist

1. `mkdir langs/<lang>`; implement stages 1–7 and the guards above. Use arbitrary
   precision integers for `N`, products and `k²`.
2. Implement `PrimeSource` (+ in-memory and sieve sources) and an integer square root.
3. Add the CLI from `cli.md`; make `core/verify.py --lang <lang> --tier fast` pass.
4. Unit tests must load `core/vectors/*.json` directly — never copy vector data.
5. Add an entry to `core/langs.json`, a `langs/<lang>/README.md`, and a row in the
   root `README.md` table.
6. Run `core/verify.py --lang <lang> --tier standard` and note timings in the README.
7. Keep generated output (`bin/`, `obj/`, `target/`, `__pycache__/`) out of git.
