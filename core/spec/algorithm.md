---
spec_version: 5
reference: langs/csharp (UInt64Factorizer, BigIntegerFactorizer) and langs/python (qsp) — all 33 targets implement v5 (SIQS + 1LP + hybrid 50d parameter selection + sparse relations) and pass every vector with 100% 7-counter parity
---

# Quadratic Sieve — Abstracted Algorithm (spec_version 5)

Language-agnostic specification shared by every implementation under `langs/`.
It describes *what* each stage computes and the invariants that must hold. Changing any
stage means bumping `spec_version`, updating the reference implementations (`langs/python`
and `langs/csharp`) first, and porting the remaining `langs/<lang>` implementations.

Spec v5 keeps the seven-stage SIQS + 1LP + byte-sieve pipeline and Spec v4's mandatory sorted
sparse `(fb_index, exp)` relation storage at every size, and makes Stage 1 parameter selection a
**hybrid keyed on the exact decimal digit count of `N`** (`TABLE_MIN_DIGITS = 50`):
1. **Below 50 decimal digits (`d < 50`):** uses **Spec v3's exact parameter selection** — the
   asymptotic bound formula `B = max(30, ceil(exp(0.5·sqrt(ln N · ln ln N))))`, bit-length step
   function for `M`, `lp_multiplier = 30`, and adaptive `2× B` doubling when `base_budget` is
   exhausted. Counters below 50d match Spec v3 bit-for-bit.
2. **At 50 decimal digits and above (`d ≥ 50`):** uses **Spec v4's deterministic digit-keyed
   parameter table** (msieve/YAFU-derived, exact integer linear interpolation on `B`) and `64×`
   deterministic sieve-extension fallback unchanged. Counters at `d ≥ 50` match Spec v4 bit-for-bit.
3. **Sparse relation storage** remains mandatory at all sizes (`d < 50` and `d ≥ 50`).

**Why 50d (`TABLE_MIN_DIGITS = 50`):** On the Full sweep (3–48d), Spec v4's table was 1.4–2.3×
slower than Spec v3 at 45–48d for C, Rust, CPython, and C# because its factor base is much smaller
there (e.g., `fb_size ≈ 1,331` vs `4,239` at 48d), requiring 3–4× more polynomials to sieve. At
50d and above, the smaller factor base wins decisively across every language family (Max gained
3–8 digits per family).

The Algorithm page's step-by-step traces (`metrics/traces.json`, produced by `core/trace.py`)
still replay the v1 reference stages: same mathematics, so the visualisation stays valid.

## What changed from v3 to v4

| # | v4 upgrade | Why & Effect |
|---|---|---|
| 1 | **Deterministic digit-keyed parameter table** | Spec v3's formula `B = ceil(exp(0.5·sqrt(ln N · ln ln N)))` plus `2×` adaptive doubling produced factor bases 4.5–10× larger than standard SIQS tables (e.g., `fb_size = 5,627` at 50d and `74,303` at 66d, driving dense GF(2) to 39.3% of C's runtime at 66d and 48.3% at 67d). Spec v4 replaces the formula with a 16-row table covering 3–70 digits (derived from **msieve** `mpqs/mpqs.c` and **YAFU** `factor/qs/siqs_aux.c`) using exact integer linear interpolation on `B` and step functions for `M` and `lp_multiplier`. At 66d, `fb_size` drops 9.5× (74,303 → 7,810) and GF(2) collapses from 39.3% to 1.3% of runtime. |
| 2 | **Deterministic sieve-extension fallback** | Spec v3 aborted an attempt and doubled `B` after `2^16 · (|FB| + 16)` sieve positions, throwing away all collected relations and triggering memory spikes (e.g., 59d jumping to `B = 726,824`, `fb_size = 29,314`). Spec v4 defines an explicit relation target `rel_target = |FB| + 32` (while keeping online GF(2) early exit) and extends deterministically along the `A`-tuple stream up to `64 × base_budget` instead of discarding work. `B *= 2` is kept only as a last-resort fallback if the deterministic polynomial stream itself is exhausted (tiny `N`). |
| 3 | **Spec-defined sparse relation storage** | In v3, C and Rust stored sparse `(fb_index, exp)` pairs (<1 GB RSS at 65–66d), while Python, C#, Go, and JS stored dense `|FB|`-length exponent arrays (3–10 GB RSS at 58–60d). Spec v4 mandates storing every full relation and 1LP waiting hub as a strictly sorted sequence of `(fb_index, exp)` pairs with `exp > 0` (typically 10–25 entries instead of thousands of zeros), cutting C# peak RSS by up to 48× (8.2 GB → 170 MB at 59d) and PyPy peak RSS by up to 13.6× (4.3 GB → 319 MB at 60d). |

## 1. Contract

| | |
|---|---|
| **Input** | `N`: an arbitrary-precision integer. Intended domain: a semiprime `N = p·q`, `p`, `q` prime; every integer `N ≥ 2` is handled (the C# `UInt64Factorizer` additionally requires `N < 2^64`). |
| **Output** | A pair `(p, q)` of integers with `p · q == N`. |
| **Outcomes** | `factored`: `1 < p < N` and `1 < q < N`. `prime`: no non-trivial factor exists; result is `(1, N)`. `invalid`: input is not an integer ≥ 2; the implementation signals an error. `failed`: `N` is composite but the sieve found no split even after fallback; the implementation signals an error (never happens for a semiprime). |
| **Order** | `(p, q)` and `(q, p)` are equally valid. Compare as sets. |
| **State** | Pure function of `N`; no randomness; no I/O. |

### Prime-source abstraction

`IPrimeSource` (C#) / `PrimeSource` (Python): `GetPrimes(digitCount)` returns the
primes whose decimal representation has exactly `digitCount` digits. Reference
implementations: in-memory list, Sieve of Eratosthenes (default upper bound
10,000,000), SQL Server (`udf_Primes`, C# only, optional).

The prime source is **not** consumed by the factorizers: their factor base is built from the Legendre filter (stage 2). Prime sources exist to *generate semiprime inputs* for samples, benchmarks and tests.

## 2. Input guards (before the sieve)

Applied in order:

1. `N` not an integer, or `N < 2` → outcome `invalid`.
2. `N` prime → outcome `prime`, result `(1, N)`. Deterministic Miller–Rabin with the first 13 prime bases `2, 3, 5, …, 41`: exact for every `N < 3.317·10^24` (all of `u64`), strong-probable-prime above that. Includes `N = 2`.
3. `N` even → `(2, N/2)`.
4. Small-prime trial division: smallest prime `p < 100` with `p < N` and `p | N` → `(p, N/p)`.
5. `N` a perfect square (`r = isqrt(N)`, `r² = N`) → `(r, r)`.

After the guards `N` is odd, not a square, composite, and has no prime factor below 100.

## 3. The seven stages (Spec v5: SIQS + 1LP + Hybrid 50d Parameter Selection + Sparse Relations)

Notation: `isqrt` = floor integer square root; all arithmetic is exact (arbitrary precision) except the v3 bound formula (for `d < 50`) and the scaled-integer log-sieve threshold and `log₂(p)` table in stages 2–3.

1. **Hybrid parameter selection (`B`, `M`, `lp_multiplier`, `rel_surplus`, `max_sieve_extensions`).**

   Let `d = decimal_digits(N)` (exact decimal digit count of positive integer `N`) and `TABLE_MIN_DIGITS = 50`.

   - **Regime A (`d < TABLE_MIN_DIGITS`, Spec v3 parameters):**
     - `B = max(30, ceil(1.0 · exp(0.5 · sqrt(ln N · ln ln N))))` in IEEE 754 double arithmetic.
     - `M` by `bits = bit_length(N)`: `bits ≤ 40 → 2048`, `≤ 64 → 4096`, `≤ 96 → 8192`, `≤ 120 → 16384`, `≤ 145 → 32768`, `> 145 → 65536`.
     - `lp_multiplier = 30`, `rel_surplus = 32`, `max_sieve_extensions = 1` (adaptive `B ← 2B` doubling after `base_budget = 2^16 · (|FB| + 16)` positions, up to 10 doublings).
   - **Regime B (`d ≥ TABLE_MIN_DIGITS`, Spec v4 table):**
     - `max_sieve_extensions = 64` (deterministic sieve extension up to `64 × base_budget`, last-resort `B ← 2B` only if the polynomial stream is exhausted).
     - Lookup from the 16-row table below (rows `< 50` retained for `sieve_params_for_digits` unit-test compatibility; active lookup uses `d ≥ 50`):
   Let `d = len(str(N))` be the exact decimal digit count of `N`. Look up `d` in the 16-row table below (anchored to **YAFU** `factor/qs/siqs_aux.c` and **msieve** `mpqs/mpqs.c`, converted from target `fb_size` to prime bound `B` via `π(B) ≈ 2·fb_size` with a modest 1LP margin above 50 digits):

   | `digits` | `B` | `M` (sieve half-width) | `lp_multiplier` | `rel_surplus` |
   |---:|---:|---:|---:|---:|
   | 3 | 30 | 2048 | 30 | 32 |
   | 12 | 120 | 2048 | 30 | 32 |
   | 15 | 270 | 4096 | 30 | 32 |
   | 18 | 360 | 4096 | 40 | 32 |
   | 21 | 520 | 4096 | 40 | 32 |
   | 24 | 930 | 8192 | 40 | 32 |
   | 27 | 1500 | 8192 | 40 | 32 |
   | 30 | 2400 | 16384 | 50 | 32 |
   | 36 | 5700 | 16384 | 50 | 32 |
   | 40 | 10000 | 32768 | 50 | 32 |
   | 45 | 18000 | 65536 | 50 | 32 |
   | 50 | 28000 | 65536 | 50 | 32 |
   | 55 | 48000 | 65536 | 50 | 32 |
   | 60 | 80000 | 131072 | 60 | 32 |
   | 65 | 145000 | 131072 | 60 | 32 |
   | 70 | 280000 | 196608 | 70 | 32 |

   **Lookup & interpolation rules (100% exact integer arithmetic, zero floating-point ambiguity):**
   - If `d ≤ 3`: use row `(3, 30, 2048, 30, 32)`.
   - If `d0 ≤ d < d1` for consecutive rows `(d0, B0, M0, lp0, rs0)` and `(d1, B1, M1, lp1, rs1)`:
     - `B = B0 + ((B1 − B0) · (d − d0)) // (d1 − d0)` (exact integer floor division; use 64-bit intermediate in fixed-width languages).
     - `M = M0`, `lp_multiplier = lp0`, `rel_surplus = rs0` (step functions).
   - If `d ≥ 70`: `M = 196608`, `lp_multiplier = 70`, `rel_surplus = 32`, and start at `B = 280000` then apply `B = (B · 115) // 100` exactly `d − 70` times.

   **Relation target:** `rel_target = |FB| + rel_surplus` (`|FB| + 32`). Online GF(2) still exits early on the first splitting dependency.

2. **Factor base (Legendre filter), sign row, and roots.**
   `primes` = the primes `p ≤ B` with `(N/p) = 1` in increasing order, plus `p = 2` (`N` is odd). If any `p | N` is met while building the base, return `(p, N/p)`.
   For every odd `p ∈ primes` compute once, by **Tonelli–Shanks**, `t_p` with `t_p² ≡ N (mod p)` (`0 ≤ t_p < p`). For `p = 2`, `t_2 = 1`.
   The factor base has `|FB| = len(primes) + 1` rows:
   - Row `0` is `−1` (sign bit: `1` if `Q_poly(x) < 0`, `0` otherwise).
   - Row `k + 1` (`k = 0 .. len(primes) − 1`) is `primes[k]`.
   Scaled `uint8` logs (Phase 3 byte sieve): `scale = 2` when `log2_q_ref < 115` (~62 digits), else `1` (preventing `uint8` overflow above 255 for arbitrarily large `N`); `logs[k] = round(log₂(primes[k]) · scale)` (ties to even; `LOG_SCALE = 2`, `LOG_SCALE_FALLBACK_BITS = 115`).

3. **SIQS + 1LP log-sieve for smooth relations (with sparse storage).**
   - **Sieve half-width `M`** (interval `x ∈ [−M, M]`, array length `L = 2·M + 1`, index `i = x + M`): from Stage 1's parameter table.
   - **Threshold `T`:**
     `slack = 4 + 1.1 · log₂ B`, `q_ref = max(1, isqrt(N >> 1) · M)`, `log2_q_ref = bit_length(q_ref) − 1`, `scale = 2 if log2_q_ref < 115 else 1`,
     `T = ceil((log2_q_ref − slack) · scale) − extra_units`,
     where `extra_units = LP_SLACK_FACTOR · bit_length(LP_bound // B) · scale // 100` (`0` with `LP_SLACK_FACTOR = 0`).
   - **1LP cofactor limit:** `LP_bound = min(B², lp_multiplier · B)` using `lp_multiplier` from Stage 1 (`0` disables 1LP).
   - **Target `A` and factor count `s`:** `A_target = isqrt(2·N) // M`.
     - If `len(primes) < 3` or `A_target < primes[1] · primes[2]` (small-`N` fallback): sieve the single centered polynomial `A = 1`, `B = isqrt(N)`, `C = B² − N` over `[−M, M]`.
     - Otherwise, let `lo_idx` be the first index `≥ 1` with `primes[lo_idx] ≥ 31` (falling back to `1` if fewer than 2 primes exist), `hi_idx = len(primes) − 1`, `q_cap = min(max(2000, primes[lo_idx]), primes[hi_idx])`. Choose the smallest `s ∈ [2, min(12, hi_idx − lo_idx + 1)]` with `q_cap^s ≥ A_target`, then decrement `s` while `s > 2` and `primes[lo_idx]^s > A_target`.
   - **Deterministic `A`-tuple sequence:**
     Compute `q_ideal = floor(A_target^(1/s))` via pure integer binary search and let `mid` be the index in `[lo_idx, hi_idx]` closest to `q_ideal` (ties break lower). Form the expanding pool `[mid, mid+1, mid−1, mid+2, mid−2, …]` clipped to `[lo_idx, hi_idx]`. Iterate `(s − 1)`-combinations of `pool` in increasing `max_pos` order; for each prefix, compute `q_last = max(1, A_target // prod(prefix))`, pick the closest unused index in `[lo_idx, hi_idx]` (walking outward `+1, −1, +2, −2, …`), sort the `s` indices, and skip duplicates via a seen set.
   - **Contini Gray-code `B` initialization & `O(1)` root updates:**
     For each `A = Π_{l=0}^{s−1} q_l`:
     - For each `l = 0 .. s − 1`: `A_l = A / q_l`, `γ = (t_{q_l} · (A_l mod q_l)^{−1}) mod q_l`; if `γ > q_l // 2`, `γ ← q_l − γ`; `B_l = A_l · γ`.
     - Initial `B = Σ B_l`.
     - For each `p = primes[k]` not dividing `A`:
       - `p = 2`: `soln1[k] = soln2[k] = (1 − B + M) mod 2`.
       - odd `p`: `a_inv = (A mod p)^{−1} mod p`, `soln1[k] = (a_inv · (t_p − B) + M) mod p`, `soln2[k] = (a_inv · (−t_p − B) + M) mod p`, and `B_ainv[l][k] = (2 · B_l · a_inv) mod p` for `l = 1 .. s − 1`.
     - Primes `p | A` have `soln1[k] = −1` and are skipped in the sieve loop (they are still trial-divided on sieve hits).
     - For `poly_idx = 0 .. 2^(s−1) − 1`:
       - If `poly_idx > 0`: let `ν = ctz(poly_idx) + 1` (`1 ≤ ν ≤ s − 1`).
         - If `((poly_idx >> ν) & 1) == 0`: `B ← B − 2·B_ν`, and for odd `p ∤ A`: `soln1[k] ← (soln1[k] + B_ainv[ν][k]) mod p`, `soln2[k] ← (soln2[k] + B_ainv[ν][k]) mod p`.
         - Else: `B ← B + 2·B_ν`, and for odd `p ∤ A`: `soln1[k] ← (soln1[k] − B_ainv[ν][k]) mod p`, `soln2[k] ← (soln2[k] − B_ainv[ν][k]) mod p`.
       - Compute exact `C = (B² − N) / A`.
       - Sieve `uint8` array `acc[0..L−1]` (`byte[]` / `bytearray`): add `logs[k]` starting at `soln1[k]` (and `soln2[k]` for odd `p`) with stride `p`, starting at `start_k`. When `s > 0` and `B ≥ 500` (`SIEVE_SKIP_MIN_BOUND`), skip primes `p ≤ 29` (`SIEVE_SKIP_MAX = 29`) in both the inner sieve loop and Gray-code root updates (they are still trial-divided on every sieve hit); otherwise `start_k = 0`. Increment `polys`.
   - **Sparse relation storage (Spec v4 mandate):**
     Every accepted relation (both full/combined relations in `relations` and waiting partial relations in `hubs`) **must** store its factor-base exponents as a strictly sorted sequence of `(fb_index, exp)` pairs with `exp > 0` and `0 ≤ fb_index < |FB|` (e.g. `tuple[tuple[int, int], ...]` in Python, `ExpPair[]` value-type struct array in C#, `Vec<(u32, u16)>` in Rust, `ExpPair *` in C). Dense `|FB|`-length exponent arrays are forbidden in v4 implementations; implementations should also avoid storing redundant `R = A·Q_poly(x)` values since Stage 6 reconstructs `Y` from `(K, exponents, cofactor)`.
   - **Hit processing, 1LP pairing, and deduplication:**
     For each `i ∈ [0, L)` with `acc[i] ≥ T`, let `x = i − M` and `Q_val = (A·x + 2·B)·x + C`. Skip `Q_val == 0`.
     Trial-divide `|Q_val|` by `primes`, emitting only non-zero `(k + 1, exp)` pairs into a reusable scratch buffer, yielding sparse list `prime_pairs` and cofactor `c`.
     Keep if `c == 1` (full relation) or `1 < c ≤ LP_bound` (1LP partial relation; guaranteed prime since no non-FB prime `≤ B` can divide `Q_poly(x)`).
     Merge `(0, 1)` (when `Q_val < 0`), `prime_pairs`, and `(idx + 1, 1)` for each `idx` in sorted `a_indices` into a single strictly sorted sparse list `e` (summing exponents on matching indices, so `e` factors `A · Q_poly(x)`).
     Compute `L = (A·x + B) mod N` and canonical key `canon = min(L, N − L)`; if `canon` was already seen in this attempt, skip it.
     - If `c == 1`: record sparse relation `(K = L, exps = e, cofactor = 1)`.
     - If `c > 1`: increment `partial_relations`. Look up `c` in `hubs`:
       - If absent: store `hubs[c] = (K = L, exps = e, cofactor = c)` and continue.
       - If present (`hub`): increment `combined_relations` and emit combined sparse relation `(K = hub.K · L mod N, exps = merge_sparse(hub.exps, e), cofactor = c)` (sorted merge summing exponents for matching `fb_index`).
   - **Deterministic sieve-extension fallback:**
     Let `base_budget = 2^16 · (|FB| + 16)` candidate positions and `max_budget = 64 · base_budget` (`MAX_SIEVE_EXTENSIONS = 64`). Continue stepping deterministically through the `A`-tuple / Gray-code stream until a dependency splits `N` (typically near `rel_target = |FB| + 32`), or `candidates_sieved ≥ max_budget`, or the `A`-tuple stream is exhausted. Only if an attempt finishes without a split (e.g. tiny `N` with `s = 0` or very small `|FB|`) does the outer loop fall back to `B ← 2·B` (up to `MAX_BOUND_DOUBLINGS = 10`).

4. **Parity vector (mod 2).**
   For each accepted relation, form the `|FB|`-bit parity bitset by iterating over its sparse `(fb_index, exp)` pairs and setting bit `fb_index` iff `exp` is odd.

5. **Online bit-packed GF(2) elimination.**
   Maintain pivot rows keyed by highest set bit, each paired with its history bitset over relation indices. Adding a relation reduces its parity vector against existing pivots; if it reduces to `0`, the history bitset is a non-zero null-space dependency `S`.

6. **Congruence of squares.**
   Given dependency `S`, iterate only over the sparse `(fb_index, exp)` pairs of relations `j ∈ S`, accumulating into a single `totals[0..|FB|−1]` array:
   `X = Π_{j∈S} K_j mod N`,
   `Y = (Π_{j∈S} cofactor_j) · Π_{k=0}^{len(primes)−1} primes[k]^{totals[k + 1] / 2} mod N`.
   (Row 0's sum `totals[0]` is guaranteed even by GF(2), so `(−1)^{totals[0]} = +1`.)
   Invariant: `X² ≡ Y² (mod N)`.

7. **Extract a factor.**
   `P = gcd(|X − Y|, N)`, `Q = gcd(X + Y, N)`. If `P ∉ {1, N}` return `(P, N/P)`; else if `Q ∉ {1, N}` return `(N/Q, Q)`.

### Dependency search order (overflow-free null-space combination)

Unchanged from v2/v3: test each new basis dependency `d_n`, then weight-2 (`d_n ⊕ d_i`) and weight-3 (`d_n ⊕ d_i ⊕ d_j`) XOR combinations with earlier basis dependencies, each weight capped at 256.

## 4. Invariants (every implementation)

- `p · q == N` exactly.
- `factored` ⇒ `1 < p < N` and `1 < q < N`.
- Stage 3: every sparse relation's `exponents` is strictly sorted by `fb_index` with every `exp > 0`; every full relation satisfies `K² ≡ (−1)^{e[0]} · Π primes[k]^{e[k+1]} (mod N)`, and every combined 1LP relation satisfies `K² ≡ cofactor² · (−1)^{e[0]} · Π primes[k]^{e[k+1]} (mod N)`.
- Stage 5: every reported dependency is non-zero, has even exponent totals (including row 0 = `−1`), and lies in the null space.
- Stage 6: `X² ≡ Y² (mod N)`.
- Determinism & cross-language parity: same `N` ⇒ identical `B`, `fb_size`, `relations`, `deps_tried`, `partial_relations`, `combined_relations`, and `polys` across every conforming v5 implementation.
- Every entry of `../vectors/semiprimes.json` is a real `PASS` (44/44) in every language, and `../vectors/isqrt.json` passes.

## 5. Edge-case behaviour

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
| cancellation / limits | none (runs to completion; deterministic sieve extension up to `64 × base_budget`, last-resort `B *= 2` at most 10 times) |

## 6. Command line contract

Every language exposes the CLI in [`cli.md`](cli.md) so `core/verify.py` can test it.

## 7. Porting checklist

1. `mkdir langs/<lang>`; implement guards and stages 1–7 (Spec v5: SIQS + 1LP + hybrid 50d parameter selection + sparse relations).
2. Implement `PrimeSource` (+ in-memory and sieve sources) and an integer square root.
3. Add the CLI from `cli.md`; make `core/verify.py --lang <lang> --tier fast` pass.
4. Unit tests must load `core/vectors/*.json` directly — never copy vector data.
5. Add an entry to `core/langs.json` (with `"spec_version": 5`), a `langs/<lang>/README.md`, and a row in the root `README.md` table.
6. Run `core/verify.py --lang <lang> --tier all` (44/44 PASS expected) and verify exact 7-counter parity against Python / C#.
7. Keep generated output (`bin/`, `obj/`, `target/`, `__pycache__/`) out of git.
