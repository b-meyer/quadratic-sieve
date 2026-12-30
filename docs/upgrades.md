# QSP Algorithm & Platform Upgrade Roadmap

This document tracks the evolution of QSP. All **33 active runtime targets** across all 6 language families now run **Spec v5 (SIQS + 1LP + byte sieve + hybrid 50d parameter selection + sparse relation storage)**. All upgrades preserve QSP's core invariant: identical single-threaded work and exact 7-counter parity across every conforming language.

---

## 1. Current State (Dec 30, 2026)

- **Spec:** `core/spec/algorithm.md` (`spec_version: 5`)
  - **Phase 1 — 1LP:** sieve hits with cofactor `1 < c ≤ min(B², lp_multiplier · B)` are kept as partials and paired hub/star (`LP_SLACK_FACTOR = 0`).
  - **Phase 2 — SIQS (Contini):** centered polynomials `Q_poly(x) = A·x² + 2·B·x + C` over `x ∈ [−M, M]`, `−1` sign row in `FB`, deterministic `A`-tuple selection near `√(2N) / M`, Gray-code `B` updates, canonical `|A·x + B|` deduplication.
  - **Phase 3 — byte sieve:** `uint8` log-sieve accumulators (`LOG_SCALE = 2`, stepping down to `1` at `log2(q_ref) ≥ 115`) and small-prime skipping (`p ≤ 29` when `s > 0` and `B ≥ 500`).
  - **Phase 5 — Spec v4 (all 33 targets):** 16-row digit-keyed parameter table (3–70 digits, derived from **msieve** and **YAFU**, exact integer linear interpolation on `B`), deterministic `64×` sieve-extension fallback, and spec-mandated sorted sparse `(fb_index, exp)` relation storage.
  - **Phase 6 — Spec v5 (hybrid 50d parameter selection, all 33 targets):** branches Stage 1 on `TABLE_MIN_DIGITS = 50`: below 50d uses Spec v3's exact formula + bit-length `M` + `lp_multiplier = 30` + adaptive `2× B` doubling (eliminating the 1.4–2.3× mid-range slowdown at 45–48d where v4's smaller FB required 3–4× more polynomials); at 50d+ uses Spec v4's table and `64×` fallback unchanged (preserving Max's +3 to +8 digit gains across all 6 families). Sorted sparse relation storage remains mandatory at every size.
- **Implementations & Parity (33 active runtime targets, 6 language families):**
  - **All 33 targets on Spec v5:** `langs/python` (6 targets incl. `python-numpy`), `langs/csharp` (8 targets), `langs/rust` (4 targets), `langs/c` (3 targets), `langs/go` (7 targets), and `langs/js` (5 targets) — 1,452/1,452 conformance PASS with 0 parity diffs on all 7 counters.
  - Verified bit-for-bit counter parity with Spec v3 below 50d (30d–48d) and bit-for-bit counter identity with Spec v4 at ≥50d (50d, 56d, 60d across all 6 families).
  - The complete list and per-target `spec_version` live in `core/langs.json`. Use `python3 core/verify.py --spec 5 --tier all` to verify.
- **Benchmarking & Recorded Metrics:**
  - `core/sweep.py --quick` (`metrics/sweep-quick.json`): fast 21-vector locked-seed iteration loop across all 33 targets.
  - `core/sweep.py` (`metrics/sweep.json`): Full sweep (5 rotated seeds, 40 s cutoff, 3–48 digits) across all 33 targets.
  - `core/sweep.py --mode max` (`metrics/sweep-max.json`): Max test — climbs digit counts from 50d upward (3 vectors per size, 60 s inner-time cutoff) for the fastest Full-sweep variant in each of the 6 language families, recording both inner time and peak RSS. Under Spec v3, Max ceilings were C Clang 66d (0.9 GB), Rust 1.100 native 65d (0.6 GB), .NET 10 AOT 59d (8.3 GB), PyPy 58d (3.2 GB), Go 1.27 PGO 58d (4.7 GB), and Deno 58d (3.0 GB).

---

## 2. Completed Phases

Phases 1–3 and Phase 5 shipped in Python and C# first (so major spec changes are validated and A/B-measured in two languages before porting to the rest of the matrix).

### Phase 1 — One Large Prime Variation (`1LP`, Spec v3a) — ✅ Shipped
**Status:** Shipped (PR #2)

- Cofactors `1 < c ≤ LP_bound` after trial division are guaranteed prime and paired hub/star into full relations (`X = x₁·x₂ mod N`, `e = e₁ + e₂`, `c` multiplied into `Y`).

### Phase 2 — Self-Initializing Quadratic Sieve (`SIQS`, Spec v3) — ✅ Shipped
**Status:** Shipped (PR #3)

- Centered polynomials `Q_poly(x) = A·x² + 2·B·x + C` over `[−M, M]` with Contini Gray-code `B` updates and `−1` sign row in `FB`, breaking the ~45d single-polynomial ceiling.

### Phase 3 — `uint8` Byte Sieve & Small-Prime Skipping — ✅ Shipped
**Status:** Shipped (PR #5, PR #6) · Small prime powers evaluated and rejected (net regression)

- `uint8` log-sieve accumulators (`LOG_SCALE = 2`, stepping to `1` at `log2(q_ref) ≥ 115`) and skipping `p ≤ 29` in the inner sieve loop for `B ≥ 500`.

### Phase 4 — 6-Language / 33-Target Matrix — ✅ Shipped
**Status:** Shipped (PRs #8–#31)

- Onboarded Rust, C, NumPy Python, Go, and JavaScript (Node.js, Bun, Deno) with exact 7-counter parity on Spec v3.

### Phase 5 — Spec v4: Deterministic Parameter Table & Sparse Relation Storage — ✅ Shipped (all 33 targets)
**Status:** Shipped across all 33 runtime targets (Python stdlib & NumPy, C#, Rust, C, Go, JS) with 44/44 conformance and exact 7-counter parity.

- **Why (evidence from `metrics/sweep-max.json`):**
  1. Spec v3's asymptotic bound formula plus `2×` adaptive doubling inflated `fb_size` 4.5–10× above standard SIQS tables (5,627 at 50d; 29,314 at 59d; 74,303 at 66d), driving dense GF(2) to 39.3% of C Clang's runtime at 66d and 48.3% at 67d.
  2. Dense `|FB|`-length exponent arrays in Python, C#, Go, and JS caused 3–9.8 GB peak RSS at 58–60d, while C and Rust (which already used sparse pairs) stayed under 1 GB through 66d.
- **Measured A/B results (identical seeded vectors, 60 s timeout, exact 7-counter parity between PyPy3 v4 and .NET 10 AOT v4):**

| Digits | Target | v3 inner (ms) | v4 inner (ms) | v3 RSS (MB) | v4 RSS (MB) | v3 `fb_size` | v4 `fb_size` | v3 GF(2) % | v4 GF(2) % |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 40 | PyPy3 | 411.7 | 390.6 | 248.3 | 222.3 | 1,510 | 616 | 3.7% | 1.9% |
| 40 | .NET 10 AOT | 93.5 | 106.8 | 42.2 | 10.7 | 1,510 | 616 | 8.1% | 1.4% |
| 48 | PyPy3 | 1,172.3 | 925.8 | 379.1 | 223.8 | 4,283 | 1,356 | 6.3% | 2.0% |
| 48 | .NET 10 AOT | 413.3 | 371.6 | 169.3 | 14.6 | 4,283 | 1,356 | 15.3% | 2.3% |
| 50 | PyPy3 | 4,778.4 | 3,647.8 | 1,005.4 | 231.2 | 5,627 | 1,515 | 4.7% | 0.9% |
| 50 | .NET 10 AOT | 1,735.0 | 1,692.6 | 555.8 | 29.1 | 5,627 | 1,515 | 11.0% | 1.0% |
| 55 | PyPy3 | TIMEOUT | 15,646.7 | — | 258.7 | 19,596 | 2,404 | — | 0.8% |
| 55 | .NET 10 AOT | 19,301.0 | 7,588.2 | 4,114.1 | 109.3 | 19,596 | 2,404 | 15.2% | 1.2% |
| 58 | PyPy3 | 16,613.1 | 14,242.3 | 2,179.8 | 264.5 | 14,518 | 3,323 | 7.9% | 1.1% |
| 58 | .NET 10 AOT | 5,602.7 | 6,105.1 | 1,139.9 | 110.7 | 14,518 | 3,323 | 17.2% | 1.9% |
| 59 | PyPy3 | TIMEOUT | 23,244.3 | — | 298.5 | 29,314 | 3,628 | — | 1.0% |
| 59 | .NET 10 AOT | 31,968.8 | 10,920.3 | 8,201.8 | 169.9 | 29,314 | 3,628 | 15.1% | 1.8% |
| 60 | PyPy3 | 35,055.6 | 18,710.1 | 4,328.9 | 319.4 | 19,181 | 3,932 | 5.5% | 1.2% |
| 60 | .NET 10 AOT | 10,317.2 | 9,786.9 | 2,129.3 | 156.6 | 19,181 | 3,932 | 16.9% | 1.7% |
| 62 | PyPy3 | — | 21,168.6 | — | 337.4 | — | 5,111 | — | 1.2% |
| 62 | .NET 10 AOT | — | 10,939.7 | — | 169.6 | — | 5,111 | — | 2.2% |
| 66 | .NET 10 AOT | — | 55,542.6 | — | 186.1 | 74,303* | 7,810 | 39.3%* | 1.3% |

*(*66d v3 reference values from C Clang in `metrics/sweep-max.json`; .NET 10 AOT v3 topped out at 59d.)*

---

### Phase 6 — Spec v5: Hybrid 50d Parameter Selection — ✅ Shipped (all 33 targets)
**Status:** Shipped across all 33 runtime targets (PR #55) with 1,452/1,452 conformance PASS and 0 parity diffs.

- **Why (evidence from the Dec 30, 2026 Full sweep vs Max sweep):**
  1. Below 50d (specifically 45–48d), Spec v4's msieve/YAFU table chose a much smaller factor base (~1,331 vs Spec v3's ~4,239 at 48d), requiring 3–4× more polynomials to sieve. That made v4 1.4–2.3× slower than v3 at 45–48d for C, Rust, CPython, and C#.
  2. At 50d and above, Spec v4's smaller factor base and `64×` sieve-extension fallback won decisively across every family (Max ceilings climbed from 58–66d to 63–69d while peak RSS dropped 1–2 orders of magnitude).
- **Change (`TABLE_MIN_DIGITS = 50`):**
  - `digits < 50`: exact Spec v3 parameter selection (bound formula, bit-length `M`, `lp_multiplier = 30`, adaptive `2× B` doubling after `base_budget`). Counters match Spec v3 bit-for-bit.
  - `digits ≥ 50`: exact Spec v4 parameter table and `64×` sieve-extension fallback unchanged. Counters match Spec v4 bit-for-bit, so recorded Max results (which start at 50d) remain valid without a rerun.
  - Sorted sparse `(fb_index, exp)` relation storage stays mandatory at every size.

---

## 3. Deferred Upgrades (Not Planned for the White Paper)

The following upgrades are explicitly deferred, each with an evidence-grounded rationale:

### Sparse Matrix Filtering + Block Lanczos / Block Wiedemann — ⏸️ Deferred
Under Spec v3, dense online GF(2) grew cubically with our oversized factor base and reached 39.3% of C Clang's runtime at 66 digits (`fb_size = 74,303`) and 48.3% at 67 digits (`fb_size = 81,240`), making Block Lanczos look urgent. After Spec v4's parameter table cut `fb_size` by 9.5× (to 7,810 at 66 digits), dense bit-packed online GF(2) dropped to **0.7%–2.3% of inner time** across the entire 40–66 digit range (1.3% at 66 digits on .NET 10 AOT). Because GF(2) is no longer a bottleneck anywhere near our 60-second Max-mode ceiling, implementing sparse filtering and Block Lanczos across 6 languages would add high complexity and parity risk for ~1% speedup. Revisit only if future work pushes past ~75–80 digits where `fb_size` exceeds ~30,000–50,000.

### Two Large Primes (`2LP`) + Pollard-rho / SQUFOF / ECM Cofactoring — ⏸️ Deferred
Double-large-prime relation harvesting requires splitting cofactors up to `B²` (via Pollard-rho, SQUFOF, or ECM) and running a deterministic graph/cycle-finding pass over partial-partial edges before GF(2). In practice `2LP` only begins to pay off substantially past ~70 digits — above the 60-second single-core ceiling of our Max test — while carrying the highest cross-language parity risk of any upgrade on the roadmap because every language would have to reproduce identical cofactor splits and cycle-merge order. With Spec v4 already pushing .NET 10 AOT to 66 digits and PyPy3 to 62 digits in 1LP, `2LP` is deferred past the white paper.

### SIMD Sieve Kernels (AVX2 / AVX-512 / NEON) — ⏸️ Deferred (Out of Scope)
Hand-tuned SIMD sieve loops are hardware- and language-specific: C, Rust, and C# expose vector intrinsics, whereas pure Python, JavaScript, and standard-library Go do not have equivalent portable SIMD primitives. Adding SIMD to only the native languages would stop measuring language/runtime performance on the same algorithm and turn the benchmark into a comparison of hand-written assembly intrinsics against scalar loops, undermining the like-for-like comparison QSP exists to make.

### Multi-Threaded SIQS (Issue #32) — ⏸️ Deferred
By Blake Meyer's Dec 29, 2026 decision, the white paper stays strictly single-threaded and Issue #32 remains open for later work outside the paper. Single-threaded execution keeps the cross-language comparison apples-to-apples because every runtime performs the exact same deterministic work on one core. Adding multi-threading would require maintaining a second parallel solver architecture per language — and a fundamentally different multi-process IPC design for Python (CPython and PyPy both have a GIL) — shifting the experiment from single-core language performance to concurrency runtime design, which is a separate research question.

---

## 4. Summary Decision Table

| Upgrade | Target Digits | Complexity | Parity Risk | Status |
|---|---:|---|---|---|
| **1-Large-Prime (`1LP`)** | ~48–52d | Low | Low | ✅ Shipped (Phase 1) |
| **SIQS** | ~55–65d+ | High | Medium | ✅ Shipped (Phase 2, Spec v3) |
| **`uint8` byte sieve & small-prime skipping** | Same (faster) | Low | Low | ✅ Shipped (Phase 3) |
| **Small prime powers** | Same (faster) | Low | Low | ❌ Not adopted (net regression) |
| **6-language / 33-target matrix** | Full matrix | Medium | Low | ✅ Shipped (Phase 4) |
| **Spec v4 parameter table & sparse relations** | 62–70d+ (10–48× less RAM) | Low | Low | ✅ Shipped in Python & C# (Phase 5); port to remaining 20 targets next |
| **Sparse matrix + Block Lanczos / Wiedemann** | 75–80d+ | Very High | High | ⏸️ Deferred (GF(2) is only 1.3% at 66d under v4) |
| **2LP + Pollard-rho / SQUFOF / ECM** | 70–85d+ | Very High | Very High | ⏸️ Deferred (pays off past ~70d, highest parity risk) |
| **SIMD sieve kernels** | Native only | Medium | Breaks parity | ⏸️ Deferred (language-specific; breaks like-for-like comparison) |
| **Multi-threaded SIQS (Issue #32)** | Multi-core | High | Medium | ⏸️ Deferred (white paper stays single-threaded per Dec 29 decision) |
