# QSP Algorithm & Platform Upgrade Roadmap

This document tracks the evolution of QSP. The current baseline is **Spec v3 (SIQS + 1LP + Phase 3 byte sieve)** across an N-language benchmark matrix, heading toward **60–65+ digit** factoring, while keeping cross-language parity, clean benchmarks, and the visual `Algorithm` walkthrough aligned.

---

## 1. Current Baseline (Spec v3: SIQS + 1LP + Phase 3)

- **Spec:** `core/spec/algorithm.md` (`spec_version: 3`)
  - **Phase 1 — 1LP:** sieve hits with cofactor `1 < c ≤ min(B², 30 · B)` are kept as partials and paired hub/star (`LP_MULTIPLIER = 30`, `LP_SLACK_FACTOR = 0`).
  - **Phase 2 — SIQS (Contini):** centered polynomials `Q_poly(x) = A·x² + 2·B·x + C` over `x ∈ [−M, M]`, `−1` sign row in `FB`, deterministic `A`-tuple selection near `√(2N) / M`, Gray-code `B` updates, canonical `|A·x + B|` deduplication, `B = max(30, ceil(exp(0.5 · sqrt(ln N · ln ln N))))` (`BOUND_FACTOR = 1.0`).
  - **Phase 3 — byte sieve:** `uint8` log-sieve accumulators (`LOG_SCALE = 2`, stepping down to `1` at `log2(q_ref) ≥ 115`) and small-prime skipping (`p ≤ 29` when `s > 0` and `B ≥ 500`).
  - Bit-packed online GF(2) elimination + overflow-free null-space combination search; budget `2^16 · (|FB| + 16)` candidate positions, `2× B` adaptive widening.
- **Implementations & Parity (33 runtime targets, 6 language families):**
  - `langs/python` (stdlib, run on `CPython 3.12`, `3.13`, `3.14`, `3.15`, and `PyPy 3.11`)
  - `langs/python-numpy` (vectorized NumPy on `CPython 3.13`)
  - `langs/csharp` (`.NET 8`, `9`, `10`, `11`; JIT and NativeAOT)
  - `langs/rust` (native Rust 1.85 and 1.100; default and native CPU builds)
  - `langs/c` (native C17; GCC 14, GCC 14 native, and Clang)
  - `langs/go` (pure Go standard library, `math/big`; Go 1.22–1.27 and Go 1.27 PGO)
  - `langs/js` (pure JavaScript, native `BigInt`; Node.js 20, 22, 24, Bun, and Deno)
  - The complete list is in `core/langs.json`.
  - **44/44 conformance** in every target and **0 parity diffs** on all 7 counters (`B`, `fb_size`, `relations`, `deps_tried`, `partial_relations`, `combined_relations`, `polys`).
- **Benchmarking:**
  - `core/sweep.py --quick --headline` (one headline target per family: CPython 3.14, .NET 11, Rust, C, Go, Node.js; 6 s cutoff): fast iteration loop.
  - `core/sweep.py --quick` (all targets, locked seeds) and `--merge` for single-target refreshes.
  - `core/sweep.py` (5 rotated seeds, 40 s cutoff): full ceiling sweep. Runs one target per language family by default; add `--all` to run every registered target. The recorded Spec v3 refresh (`metrics/sweep.json`, 18 Dec 2026) covers all 33 current targets, including Go and JavaScript.

---

## 2. Upgrade Sequence & Status

Phases 1–3 shipped in Python and C# first (so major spec changes were only implemented twice), then every later language was onboarded against the settled Spec v3.

### Phase 1 — One Large Prime Variation (`1LP`, Spec v3a) — ✅ Shipped
**Status:** Shipped (PR #2)

- **What changed:**
  - In Stage 3c, after trial-dividing a sieve hit `Q(x)` by `FB`, if the remaining cofactor `c` satisfies `1 < c ≤ LP_bound` (with `LP_bound = min(B², 30 · B)`), `c` is guaranteed prime.
  - Partials are stored by `c` and paired hub/star: the first partial per `c` is the hub, and each later partial with the same `c` combines with it into one full relation:
    - `X = x₁ · x₂ mod N`
    - `e_combined = e₁ + e₂`
    - `c` is carried into the square-root product `Y` (no modular inverse needed, since `c²` is already a square on the RHS).
  - `LP_MULTIPLIER = 30` and `LP_SLACK_FACTOR = 0` (no extra sieve slack) won the A/B tuning.
- **Result:** Stages 1–2 and 4–7 stayed essentially unchanged; counters `partial_relations` and `combined_relations` are bit-exact across languages.

### Phase 2 — Self-Initializing Quadratic Sieve (`SIQS`, Spec v3) — ✅ Shipped
**Status:** Shipped (PR #3) · broke the ~45d single-polynomial ceiling (`.NET 11`: 45d in 0.44 s, 50d in 1.54 s, 55d in 4.48 s)

- **Why SIQS instead of plain MPQS:**
  - Single-polynomial `Q(x) = (x₀ + i)² − N` grows linearly with `i`, causing smooth-number density to collapse past ~45 digits.
  - Centered polynomials `Q(x) = (A·x + B)² − N = A · (A·x² + 2·B·x + C)` over `x ∈ [-M, M]` keep `|Q(x)| ≈ M · √(N/2)` small and flat across millions of candidates.
  - Choosing `A` as a product of `s` factor-base primes and stepping through `2^(s-1)` values of `B` via **Gray code** avoids recomputing Tonelli–Shanks roots per polynomial.
- **What changed:**
  - Bumped `spec_version` to **3**.
  - Added a `-1` sign row to `FB` (since `Q(x)` takes negative values inside `[-M, M]`).
  - Stage 3 became a loop over `(A, B)` polynomials with Gray-code root updates; `A`'s prime factors are added to each relation's exponent vector.
  - Combined with Phase 1 (`1LP`); added the `polys` counter.
  - **Future parallelism:** Polynomials are embarrassingly parallel, setting up multi-core runs cleanly later.

### Phase 3 — Low-Level Sieve Refinements — ✅ Shipped
**Status:** Shipped (PR #4)

- **Byte-sized sieve accumulators (`uint8` / `byte[]`):** ✅ Shipped. Scaled logs fit in 1 byte per cell (`LOG_SCALE = 2`, stepping down to `1` at `log2(q_ref) ≥ 115`), shrinking the sieve array 4×.
- **Skip smallest primes in inner sieve loop:** ✅ Shipped. Primes `p ≤ 29` are skipped in the inner sieve loop and Gray-code root updates when `s > 0` and `B ≥ 500`; they are still trial-divided on every sieve hit.
- **Small prime powers (`p², p³`):** ❌ Not adopted. A/B-tested and dropped after showing a net regression on 39d–55d.

### Phase 4 — Scale the N-Language Matrix — ✅ Shipped
**Status:** Shipped. Every target below implements Spec v3 with 44/44 conformance and exact 7-counter parity.

- **Native compiled baselines:** ✅ **Rust** (`langs/rust`, PR #5) and **C** (`langs/c`, PR #6) establish the native ceiling alongside `.NET` and `PyPy`.
- **Library-accelerated variants:** ✅ **NumPy / vectorized Python** (`langs/python-numpy`, PR #7), a separate target from stdlib `langs/python`.
- **Managed & scripting runtimes:** ✅ **Go** (`langs/go`, pure standard library) and ✅ **JavaScript** (`langs/js`, Node.js / V8, native `BigInt`), both zero-dependency Spec v3 ports.
- **Full sweep refresh:** Re-run the 5-seed `Full sweep` after major spec milestones so the dashboard's headline results stay current. The recorded Full sweep in `metrics/sweep.json` includes Go and JavaScript; all 33 current targets solved all 320 vectors with exact 7-counter parity.

### Phase 5 — 60+ Digit Scaling (Defer Until Needed) — ⏳ Not built yet
**Priority:** Low (only worthwhile past ~60–65 digits) · **Disruption:** High

- **Two Large Primes (`2LP`) + Pollard-rho / SQUFOF / ECM cofactoring:** Requires a graph/cycle-finding pass over partial-partial relations and fast cofactor splitting. High code and parity complexity; wait until `SIQS + 1LP` ceilings demand it.
- **Sparse matrix filtering + Block Lanczos / Block Wiedemann:** Our bit-packed online GF(2) is still a tiny fraction of runtime at 45–55 digits. Only needed once `|FB|` grows past ~10,000–50,000 primes (like the 80-digit `msieve` example) and GF(2) starts dominating the dashboard's stage breakdown.
- **Multi-threaded polynomial sieving:** Add once single-threaded SIQS parity is locked in.
- **SIMD sieve kernels:** Optional native-language speed-up; not built yet.

---

## 3. Summary Decision Table

| Upgrade | Target Digits | Complexity | Parity Risk | Status |
|---|---:|---|---|---|
| **1-Large-Prime (`1LP`)** | ~48–52d | Low | Low | ✅ Shipped (Phase 1) |
| **SIQS** | ~55–65d+ | High | Medium (needs deterministic `A`/`B` spec) | ✅ Shipped (Phase 2, Spec v3) |
| **`uint8` byte sieve & small-prime skipping** | Same (faster) | Low | Low | ✅ Shipped (Phase 3) |
| **Small prime powers** | Same (faster) | Low | Low | ❌ Not adopted (net regression) |
| **Native languages (Rust, C)** | Native ceiling | Medium | Low (uses v3 spec) | ✅ Shipped (Phase 4) |
| **NumPy Python** | Faster Python | Medium | Low (uses v3 spec) | ✅ Shipped (Phase 4) |
| **Go, JavaScript (Node.js)** | N-language matrix | Medium | Low (uses v3 spec) | ✅ Shipped (Phase 4) |
| **2LP + ECM + Block Lanczos** | 65–80d+ | Very High | High | ⏳ Not built yet (defer until >60d) |
