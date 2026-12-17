---
spec_version: 3
reference: langs/csharp (UInt64Factorizer, BigIntegerFactorizer) and langs/python (qsp) — both implement v3 (SIQS + 1LP) and pass every vector with 100% counter parity
---

# Quadratic Sieve — Abstracted Algorithm (spec_version 3)

Language-agnostic specification shared by every implementation under `langs/`.
It describes *what* each stage computes and the invariants that must hold. Changing any
stage means bumping `spec_version`, updating every `langs/<lang>` and, if inputs change,
`../vectors/*.json`, in the same commit.

Spec v3 keeps the seven-stage pipeline (and therefore the six stations of the Algorithm page:
factor base, sieve, parity matrix, GF(2) elimination, congruence of squares, gcd) and upgrades
stage 3 from v2's single-polynomial sieve to the **Self-Initializing Quadratic Sieve (SIQS,
Contini 1999)** combined with the **One Large Prime variation (1LP)**. The Algorithm page's
step-by-step traces (`metrics/traces.json`, produced by `core/trace.py`) still replay the v1
reference stages: same mathematics, so the visualisation stays valid.

## What changed from v2 to v3

| # | v3 upgrade | Effect |
|---|---|---|
| 1 | **One Large Prime variation (1LP)** | Cofactors `1 < c ≤ min(B², 30 · B)` after trial division are kept as partials; hub/star pairing merges `k` partials sharing `c` into `k − 1` full relations (no modular inverse: `c` rides into `Y` in stage 6). `LP_MULTIPLIER = 30`, `LP_SLACK_FACTOR = 0`. |
| 2 | **SIQS centered polynomials** | `Q_poly(x) = A·x² + 2·B·x + C` over `x ∈ [−M, M]` with `C = (B² − N) / A` and `(A·x + B)² ≡ A · Q_poly(x) (mod N)`, keeping `|Q_poly(x)| ≈ M · √(N/2)` flat instead of growing linearly. |
| 3 | **Sign row `−1` in FB** | `FB[0] = −1` tracks the sign of `Q_poly(x)` inside `[−M, M]`; `|FB| = len(primes) + 1`. |
| 4 | **Deterministic `A`-tuple selection & Contini Gray-code `B` updates** | `A` is a product of `s` distinct odd FB primes near `√(2N) / M`; stepping through `2^(s−1)` values of `B` via Gray code updates roots in `O(1)` per prime without recomputing Tonelli–Shanks. |
| 5 | **Canonical `|A·x + B|` deduplication** | Relations (full and partial) are deduplicated by `min(L, N − L)` where `L = (A·x + B) mod N`, eliminating trivial duplicates when distinct `A` tuples hit the same `|A·x + B|`. |
| 6 | **SIQS smoothness bound** | `BOUND_FACTOR = 1.0` (`B = max(30, ceil(exp(0.5 · sqrt(ln N · ln ln N))))`), tuned for SIQS + 1LP; adds the `polys` counter alongside `partial_relations` and `combined_relations`. |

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

The prime source is **not** consumed by the factorizers: their factor base is built from the Legendre filter (stage 2). Prime sources exist to *generate semiprime inputs* for samples, benchmarks and tests.

## 2. Preconditions (guards, run in this order before stage 1)

1. `N` not an integer, or `N < 2` → outcome `invalid`.
2. `N` prime → outcome `prime`, result `(1, N)`. Deterministic Miller–Rabin with the first 13 prime bases `2, 3, 5, …, 41`: exact for every `N < 3.317·10^24` (all of `u64`), strong-probable-prime above that. Includes `N = 2`.
3. `N` even → `(2, N/2)`.
4. Small-prime trial division: smallest prime `p < 100` with `p < N` and `p | N` → `(p, N/p)`.
5. `N` a perfect square (`r = isqrt(N)`, `r² = N`) → `(r, r)`.

After the guards `N` is odd, not a square, composite, and has no prime factor below 100.

## 3. The seven stages (Spec v3: SIQS + 1LP)

Notation: `isqrt` = floor integer square root; all arithmetic is exact (arbitrary precision) except the real-valued bound in stage 1 and the scaled-integer log-sieve accumulators.

1. **Smoothness bound `B`** (largest factor-base prime).
   `B = max(30, ceil(exp(0.5 · sqrt(ln N · ln ln N))))` in IEEE double arithmetic (`BOUND_FACTOR = 1.0`).

2. **Factor base (Legendre filter), sign row, and roots.**
   `primes` = the primes `p ≤ B` with `(N/p) = 1` in increasing order, plus `p = 2` (`N` is odd). If any `p | N` is met while building the base, return `(p, N/p)`.
   For every odd `p ∈ primes` compute once, by **Tonelli–Shanks**, `t_p` with `t_p² ≡ N (mod p)` (`0 ≤ t_p < p`). For `p = 2`, `t_2 = 1`.
   The factor base has `|FB| = len(primes) + 1` rows:
   - Row `0` is `−1` (sign bit: `1` if `Q_poly(x) < 0`, `0` otherwise).
   - Row `k + 1` (`k = 0 .. len(primes) − 1`) is `primes[k]`.
   Scaled `uint8` logs (Phase 3 byte sieve): `scale = 2` when `log2_q_ref < 115` (~62 digits), else `1` (preventing `uint8` overflow above 255 for arbitrarily large `N`); `logs[k] = round(log₂(primes[k]) · scale)` (ties to even; `LOG_SCALE = 2`, `LOG_SCALE_FALLBACK_BITS = 115`).

3. **SIQS + 1LP log-sieve for smooth relations.**
   - **Sieve half-width `M`** (interval `x ∈ [−M, M]`, array length `L = 2·M + 1`, index `i = x + M`):
     deterministic function of `bits = bit_length(N)`:
     `bits ≤ 40 → 2048`, `≤ 64 → 4096`, `≤ 96 → 8192`, `≤ 120 → 16384`, `≤ 145 → 32768`, `> 145 → 65536`.
   - **Threshold `T`:**
     `slack = 4 + 1.1 · log₂ B`, `q_ref = max(1, isqrt(N >> 1) · M)`, `log2_q_ref = bit_length(q_ref) − 1`, `scale = 2 if log2_q_ref < 115 else 1`,
     `T = ceil((log2_q_ref − slack) · scale) − extra_units`,
     where `extra_units = LP_SLACK_FACTOR · bit_length(LP_bound // B) · scale // 100` (`0` with `LP_SLACK_FACTOR = 0`).
   - **1LP cofactor limit:** `LP_bound = min(B², LP_MULTIPLIER · B)` with `LP_MULTIPLIER = 30` (`0` disables 1LP).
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
   - **Hit processing, 1LP pairing, and deduplication:**
     For each `i ∈ [0, L)` with `acc[i] ≥ T`, let `x = i − M` and `Q_val = (A·x + 2·B)·x + C`. Skip `Q_val == 0`.
     Trial-divide `|Q_val|` by `primes`, yielding exponent vector `e_primes` and cofactor `c`.
     Keep if `c == 1` (full relation) or `1 < c ≤ LP_bound` (1LP partial relation; guaranteed prime since no non-FB prime `≤ B` can divide `Q_poly(x)`).
     Build full exponent vector `e` of length `|FB|`:
     `e[0] = 1 if Q_val < 0 else 0`, `e[k + 1] = e_primes[k]`, then `e[idx + 1] += 1` for each `idx` of `A`'s prime factors (so `e` factors `A · Q_poly(x)`).
     Compute `L = (A·x + B) mod N` and canonical key `canon = min(L, N − L)`; if `canon` was already seen in this attempt, skip it.
     - If `c == 1`: record relation `(K = L, exps = e, cofactor = 1)`.
     - If `c > 1`: increment `partial_relations`. If `c` is not in `hubs`, store as hub `hubs[c]` and continue. Otherwise pair with `hub = hubs[c]` into a combined full relation `(K = hub.K · L mod N, exps = hub.exps + e, cofactor = c)` and increment `combined_relations`.
   - **Budget & widening:** Each attempt sieves at most `2^16 · (|FB| + 16)` candidate positions before doubling `B ← 2B` and restarting (at most 10 doublings, then outcome `failed`).

4. **Parity matrix (bit-packed).** Each full/combined relation contributes `e mod 2` over `|FB|` bits (bit 0 = sign `−1`).

5. **GF(2) elimination, online null space.** Bit-packed incremental pivot basis reporting dependencies as soon as they appear (unchanged from v2).

6. **Congruence of squares.** For a dependency `S`:
   `X = Π_{j∈S} K_j mod N`,
   `Y = (Π_{j∈S} cofactor_j) · Π_{k=0}^{len(primes)−1} primes[k]^{(Σ_{j∈S} e_j[k + 1]) / 2} mod N`.
   (Row 0's sum `Σ e_j[0]` is guaranteed even by GF(2), so `(−1)^{Σ e_j[0]} = +1`.)
   Invariant: `X² ≡ Y² (mod N)`.

7. **Extract a factor.**
   `P = gcd(|X − Y|, N)`, `Q = gcd(X + Y, N)`. If `P ∉ {1, N}` return `(P, N/P)`; else if `Q ∉ {1, N}` return `(N/Q, Q)`.

### Dependency search order (overflow-free null-space combination)

Unchanged from v2: test each new basis dependency `d_n`, then weight-2 (`d_n ⊕ d_i`) and weight-3 (`d_n ⊕ d_i ⊕ d_j`) XOR combinations with earlier basis dependencies, each weight capped at 256.

## 4. Invariants (every implementation)

- `p · q == N` exactly.
- `factored` ⇒ `1 < p < N` and `1 < q < N`.
- Stage 3: every full relation satisfies `K² ≡ (−1)^{e[0]} · Π primes[k]^{e[k+1]} (mod N)`, and every combined 1LP relation satisfies `K² ≡ cofactor² · (−1)^{e[0]} · Π primes[k]^{e[k+1]} (mod N)`.
- Stage 5: every reported dependency is non-zero, has even exponent totals (including row 0 = `−1`), and lies in the null space.
- Stage 6: `X² ≡ Y² (mod N)`.
- Determinism & cross-language parity: same `N` ⇒ identical `B`, `fb_size`, `relations`, `deps_tried`, `partial_relations`, `combined_relations`, and `polys` across every conforming implementation.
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
| cancellation / limits | none (runs to completion; budget doubles `B` at most 10 times) |

## 6. Command line contract

Every language exposes the CLI in [`cli.md`](cli.md) so `core/verify.py` can test it.

## 7. Porting checklist

1. `mkdir langs/<lang>`; implement guards and stages 1–7 (Spec v3: SIQS + 1LP).
2. Implement `PrimeSource` (+ in-memory and sieve sources) and an integer square root.
3. Add the CLI from `cli.md`; make `core/verify.py --lang <lang> --tier fast` pass.
4. Unit tests must load `core/vectors/*.json` directly — never copy vector data.
5. Add an entry to `core/langs.json`, a `langs/<lang>/README.md`, and a row in the root `README.md` table.
6. Run `core/verify.py --lang <lang> --tier all` (44/44 PASS expected) and verify exact 7-counter parity against Python / C#.
7. Keep generated output (`bin/`, `obj/`, `target/`, `__pycache__/`) out of git.
