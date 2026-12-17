---
spec_version: 2
reference: langs/csharp (UInt64Factorizer, BigIntegerFactorizer) and langs/python (qsp) — both implement v2 and pass every vector
---

# Quadratic Sieve — Abstracted Algorithm (spec_version 2)

Language-agnostic specification shared by every implementation under `langs/`.
It describes *what* each stage computes and the invariants that must hold. Changing any
stage means bumping `spec_version`, updating every `langs/<lang>` and, if inputs change,
`../vectors/*.json`, in the same commit.

Spec v2 keeps the seven stages (and therefore the six stations of the Algorithm page:
factor base, sieve, parity matrix, GF(2) elimination, congruence of squares, gcd) but
replaces v1's brute-force Gödel scan and 32-bit-fragile null-space loop with a real
sieve. The Algorithm page's step-by-step traces (`metrics/traces.json`, produced by
`core/trace.py`) still replay the v1 reference stages: same mathematics, so the
visualisation stays valid; v2 only changes *how* relations and dependencies are found.

## What changed from v1

| # | v2 recommendation | Fixes |
|---|---|---|
| 1 | Guards and fast paths: `N = 2`, evens, small-prime trial division, perfect squares, deterministic Miller–Rabin primes | `N = 2` crash, evens/squares hanging on `r = 0`, the 27-digit prime, tiny `N` such as `69`, `2743` |
| 2 | Legendre-filtered factor base: only primes with `(N/p) = 1` | v1 wasted ~half the base on primes that can never divide `Q(x)` |
| 3 | Tonelli–Shanks roots + log-sieve (root stepping) instead of trial-dividing every `k² mod N` | orders of magnitude fewer candidates to factor (only sieve hits are divided out) |
| 4 | Bit-packed GF(2) elimination (`ulong[]` / Python `int`) reporting dependencies online | no dense `int[][]` matrix; word-wise XOR; dependencies appear as relations arrive |
| 5 | Overflow-free null-space combination: test each basis vector, then XOR combinations; never `1 << nullity` | `3000001570000187` (nullity 32) and `140739635773439` (31) |
| 6 | Adaptive relation fallback: keep sieving; if the budget runs out, double `B` | premature `failed` / `(1, N)` results |

## Tuning revisions (spec_version 2)

The seven stages and their outputs are unchanged; the *speed* constants and the log representation of stage 3 were
re-tuned on the 5-seed sweep and the Quick bench (A/B on PyPy 3, 12d-43d):

| Constant | before | after | effect |
|---|---|---|---|
| log-sieve slack | `4 + 1.5 · log₂ B` | `4 + 1.1 · log₂ B` | fewer false-positive trial divisions per block |
| candidate budget per attempt | `2^14 · (|FB| + 16)` | `2^16 · (|FB| + 16)` | an attempt finishes instead of discarding its relations and restarting at `2B` |
| log accumulators | `float` logs, `T = log₂ Q(s) − slack` | integers `round(log₂ p · 16)`, `T = ceil((floor(log₂ Q(s)) − slack) · 16)` | exact cross-language parity of `relations` / `deps_tried` |

All three are correctness-neutral (stage 3c still verifies smoothness exactly and stage 1's bound may
be any value), so `spec_version` stays 2; every implementation must use the new values so that
`B`, `fb_size`, `relations` and `deps_tried` stay identical across languages.

## 1. Contract

| | |
|---|---|
| **Input** | `N`: an arbitrary-precision integer. Intended domain: a semiprime `N = p·q`, `p`, `q` prime; every integer `N ≥ 2` is handled (the C# `UInt64Factorizer` additionally requires `N < 2^64`). |
| **Output** | A pair `(p, q)` of integers with `p · q == N`. |
| **Outcomes** | `factored`: `1 < p < N` and `1 < q < N`. `prime`: no non-trivial factor exists; result is `(1, N)`. `invalid`: input is not an integer ≥ 2; the implementation signals an error. `failed`: `N` is composite but the sieve found no split even after widening the bound; the implementation signals an error (never happens for a semiprime). |
| **Order** | `(p, q)` and `(q, p)` are equally valid. Compare as sets. |
| **State** | Pure function of `N`; no randomness; no I/O. |

### Prime-source abstraction

`IPrimeSource` (C#) / `PrimeSource` (Python): `GetPrimes(digitCount)` returns the
primes whose decimal representation has exactly `digitCount` digits. Reference
implementations: in-memory list, Sieve of Eratosthenes (default upper bound
10,000,000), SQL Server (`udf_Primes`, C# only, optional).

The prime source is **not** consumed by the factorizers: their factor base is built from the Legendre filter (stage 2). Prime sources exist to
*generate semiprime inputs* (e.g. multiply two 8-digit primes) for samples,
benchmarks and tests. A port needs the interface and at least the in-memory and
sieve sources; database sources are optional.

## 2. Preconditions (guards, run in this order before stage 1)

1. `N` not an integer, or `N < 2` → outcome `invalid`.
2. `N` prime → outcome `prime`, result `(1, N)`. Deterministic Miller–Rabin with the first 13
   prime bases `2, 3, 5, …, 41`: exact for every `N < 3.317·10^24` (so for all of `u64`), a
   strong-probable-prime test with the same fixed bases above that. This includes `N = 2`.
   The cost is a few modular exponentiations, so primes (even 27 digits) return without sieving.
3. `N` even → `(2, N/2)`.
4. Small-prime trial division: the smallest prime `p < 100` with `p < N` and `p | N` →
   `(p, N/p)`. This handles `69 = 3·23`, `2743 = 13·211` and any `N` with a factor below 100.
5. `N` a perfect square (`r = isqrt(N)`, `r² = N`) → `(r, r)`.

After the guards `N` is odd, not a square, composite, and has no prime factor below 100, so
`isqrt(N) + 1` is the first sieve point and `Q(x) = x² − N > 0` for every sieved `x`. The
`r = 0` case (`Q(x) = 0`, i.e. `x² ≡ 0 mod N`) cannot occur for `x > √N`; an implementation that
evaluates `k² mod N` must still skip `r = 0` rather than loop.

## 3. The seven stages

Notation: `isqrt` = floor integer square root; `Q(x) = x² − N`; all arithmetic is exact
(arbitrary precision) except the real-valued bound in stage 1 and the log-sieve accumulators.

1. **Smoothness bound `B`** (largest factor-base prime).
   `B = max(30, ceil(3 · exp(0.5 · sqrt(ln N · ln ln N))))` in IEEE double arithmetic.
   (e.g. `N = 10403 → B = 30`, `N = 7944981602881637 → B = 934`.)
   The constant 3 was tuned on random 20–60-bit-factor semiprimes; any bound is *correct*, only
   speed changes, because stage 3 verifies smoothness exactly.

2. **Factor base (Legendre filter) and roots.** `FB` = the primes `p ≤ B` with `(N/p) = 1`,
   i.e. `N^((p−1)/2) ≡ 1 (mod p)`, in increasing order, plus `p = 2` (N is odd). A prime with
   `p | N` that is met while building the base is itself a factor: return `(p, N/p)`.
   For every odd `p ∈ FB` compute once, by **Tonelli–Shanks**, `r_p` with `r_p² ≡ N (mod p)`;
   the two roots of `x² ≡ N` are `r_p` and `p − r_p`. For `p = 2` the root is `1` (odd `x`).
   `|FB|` is the number of rows of the parity matrix. `Q(x)` is positive, so no `−1` row is needed.

3. **Log-sieve for smooth relations.**
   Candidates are `x = x₀ + i` with `x₀ = isqrt(N) + 1`, processed in blocks `[s, s + S)`
   (block sizes `1024, 2048, … , 32768`). For each block:
   a. `acc[i] = 0`; for each `p ∈ FB` and each root `ρ ∈ {r_p, p − r_p}` (just `1` for `p = 2`), step
      `i = (ρ − s) mod p, + p, + 2p, …` and add the **scaled integer log** `round(log₂ p · 16)` to `acc[i]` (integer accumulators: no float rounding, so every language sieves the same positions).
   b. Threshold `T = ceil((floor(log₂ Q(s)) − slack) · 16)` with `slack = 4 + 1.1 · log₂ B` (prime powers are not
      sieved, the slack absorbs them). Only positions with `acc[i] ≥ T` are examined.
   c. For each such `x`, divide `Q(x)` by the factor-base primes. If it reduces to 1 the
      relation `(x, Q(x), e)` is recorded (`e[i]` = exponent of `FB[i]`); otherwise it is dropped.
      Smoothness is verified exactly, so the log threshold can only cost speed, never correctness.
   Relations are consumed in discovery order (increasing `x`). The relation budget per attempt is
   `2^16 · (|FB| + 16)` candidate positions; when it is exhausted the attempt **widens**:
   `B ← 2B` and stages 2–7 restart (**adaptive fallback**, at most 10 doublings, then outcome `failed`).

4. **Parity matrix (bit-packed).** Each relation contributes the column
   `e mod 2` over `FB`, held as a bitset of `|FB|` bits (`ulong[]` in C#, a Python `int`).
   There is no dense `B × M` matrix: relations are fed into stage 5 as they appear.

5. **GF(2) elimination, online null space.** Maintain pivot rows keyed by highest set bit,
   each with a *history* bitset over relation indices. A new column is reduced by XOR with pivot
   rows (updating its history). If it becomes zero, its history is a **dependency**: the selected
   relations' exponent vectors sum to an even vector. If it does not, it becomes a new pivot row.
   Every dependency reported this way is a distinct null-space basis vector, so the number of
   dependencies equals the nullity, found as soon as `|FB| + 1 + k` relations exist, for any nullity.

6. **Congruence of squares.** For a dependency `S`:
   `X = Π_{j∈S} x_j mod N`, `Y = Π FB[i]^{(Σ_{j∈S} e_j[i]) / 2} mod N`. Invariant: `X² ≡ Y² (mod N)`.

7. **Extract a factor.**
   `P = gcd(|X − Y|, N)`, `Q = gcd(X + Y, N)`. If `P ∉ {1, N}` return `(P, N/P)`; else if
   `Q ∉ {1, N}` return `(N/Q, Q)`.

### Dependency search order (overflow-free null-space combination)

Dependencies are tested online, each as soon as stage 5 reports it:

1. the new basis dependency `d_n` itself;
2. then, if it was trivial, XOR combinations of `d_n` with the *earlier* basis dependencies:
   all pairs `d_n ⊕ d_i` (`i = 0, 1, …`), then all triples `d_n ⊕ d_i ⊕ d_j` (`i < j`),
   each weight capped at 256 combinations.

Nothing here depends on `2^nullity`: counters are indices into the list of basis vectors, never
shifts by the nullity. Implementations must not use a 32-bit `1 << nullity`; `nullity ≥ 31` is
normal (v1 hit it on `140739635773439` and `3000001570000187`). Because dependencies are
independent (each contains its own newest relation), any XOR combination is non-zero.

## 4. Invariants (every implementation)

- `p · q == N` exactly.
- `factored` ⇒ `1 < p < N` and `1 < q < N`.
- Stage 3: every relation satisfies `x² − N = Q(x) = Π FB[i]^e[i]` and `x > √N`.
- Stage 5: every reported dependency is non-zero, has even exponent totals, and lies in the null space.
- Stage 6: `X² ≡ Y² (mod N)`.
- Determinism: same `N` ⇒ same result (including factor order within one implementation).
- Every entry of `../vectors/semiprimes.json` is a real `PASS` (no `known_failures`) in every language,
  and `../vectors/isqrt.json` passes.

## 5. Edge-case behaviour (v2)

| Input | Outcome |
|---|---|
| `N < 2`, non-integer text | `invalid` |
| `2`, any prime (any size) | `prime`, `(1, N)` |
| even composite | `(2, N/2)` |
| composite with a prime factor < 100 | `(p, N/p)` for the smallest such `p` (`69 → 3×23`, `2743 → 13×211`) |
| perfect square | `(√N, √N)` |
| odd semiprime of any size, any nullity | non-trivial split |
| odd non-square composite, all factors ≥ 100 | split if found (it is, in practice), else `failed` |
| `N ≥ 2^64` | `BigIntegerFactorizer` / Python `int`; the C# `UInt64Factorizer` is for `N < 2^64` |
| cancellation / limits | none (runs to completion; budget doubles `B` at most 10 times) |

### v1 reference deviations — resolved in v2

v1 documented these defects of the original C# code; all are fixed by v2 and none remain:
`1 << Nullity` wrapping (`nullity ≥ 31`), RREF indexing row `B` on full-rank matrices, `r = 0`
candidates looping forever (evens, squares), sieve exhaustion leaving null relations, and `N = 2`
raising `IndexOutOfRangeException`. The v1 sieve found no split for `69`, `785`, `1671`, `2743`;
v2's trial division and Legendre-filtered base split all of them.

The C# README mentions passing a prime source to the factorizer constructors; the code has no such
constructor (still true).

## 6. Command line contract

Every language exposes the CLI in [`cli.md`](cli.md) so `core/verify.py` can test it.

## 7. Porting checklist

1. `mkdir langs/<lang>`; implement guards and stages 1–7. Use arbitrary precision for `N`, products
   and `X, Y` (the sieve itself may use machine integers when `Q(x)` fits).
2. Implement `PrimeSource` (+ in-memory and sieve sources) and an integer square root.
3. Add the CLI from `cli.md`; make `core/verify.py --lang <lang> --tier fast` pass.
4. Unit tests must load `core/vectors/*.json` directly — never copy vector data.
5. Add an entry to `core/langs.json`, a `langs/<lang>/README.md`, and a row in the root `README.md` table.
6. Run `core/verify.py --lang <lang> --tier all` (44/44 PASS expected) and note timings in the README.
7. Keep generated output (`bin/`, `obj/`, `target/`, `__pycache__/`) out of git.

