# QSP Algorithm & Platform Upgrade Roadmap

This document tracks the planned evolution of QSP from our current **Spec v2 (tuned single-polynomial Quadratic Sieve)** toward **55–65+ digit** factoring and an N-language benchmark matrix, while keeping cross-language parity, clean benchmarks, and the visual `Algorithm` walkthrough aligned.

---

## 1. Current Baseline (Spec v2 + Stage 3 Tuning)

- **Spec:** `core/spec/algorithm.md` (`spec_version: 2`, Stage 3 tuning pass `2e09b12`)
  - Single polynomial `Q(x) = x² − N` for `x = isqrt(N) + 1 + i`
  - Smoothness bound `B = max(30, ceil(3 · exp(0.5 · sqrt(ln N · ln ln N))))`
  - Legendre-filtered factor base + Tonelli–Shanks modular square roots
  - Scaled integer log-sieve (`round(log₂ p · 16)`, `slack = 4 + 1.1 · log₂ B`, budget `2^16 · (|FB| + 16)`, `2× B` adaptive widening)
  - Bit-packed online GF(2) elimination (`ulong[]` in C#, arbitrary-precision `int` in Python) + overflow-free null-space combination
- **Implementations & Parity:**
  - `langs/python` (stdlib, run on `CPython 3.12`, `3.13`, `3.14`, and `PyPy 3.11`)
  - `langs/csharp` (`.NET 8`, `9`, `10`, `11`)
  - **44/44 conformance** across all 8 targets and **163/163 exact parity** on `Quick bench` (`B`, `fb_size`, `relations`, `deps_tried`).
- **Benchmarking:**
  - `core/sweep.py --quick --headline` (`CPython 3.14`, `PyPy 3.11`, `.NET 11`, 6 s cutoff): **~50 s** fast iteration loop.
  - `core/sweep.py --quick` (all 8 targets, locked seeds) and `--merge` for single-target refreshes.
  - `core/sweep.py` (5 rotated seeds, 40 s cutoff): full ceiling sweep (pre-tuning ceilings: 42d CPython, 43d `.NET 8–10`, 45d `PyPy 3` & `.NET 11`; post-tuning full sweep pending).

---

## 2. Recommended Upgrade Sequence

Keep only **Python + C#** in lockstep while the algorithm jumps from single-polynomial QS to SIQS, so major spec changes are only implemented twice. Once **Spec v3 (1LP + SIQS)** settles, onboard additional languages against the stable v3 spec.

### Phase 1 — One Large Prime Variation (`1LP`, Spec v3a)
**Priority:** High (next up) · **Disruption:** Low · **Expected gain:** ~1.5–2× relation yield, +3–5 digit ceiling

- **What changes:**
  - In Stage 3c, after trial-dividing a sieve hit `Q(x)` by `FB`, if the remaining cofactor `c` satisfies `1 < c ≤ LP_bound` (with `LP_bound ≤ B²`, e.g. `min(B², 100 · B)`), `c` is guaranteed prime.
  - Store `(x, e, c)` in a hash table keyed by `c`. When a second partial relation arrives with the same `c`, combine them into one full relation:
    - `X = x₁ · x₂ mod N`
    - `e_combined = e₁ + e₂`
    - Carry `c` into the square-root product `Y` (no modular inverse needed, since `c²` is already a square on the RHS).
  - Slightly relax the log-sieve threshold so single-large-prime candidates survive the sieve filter.
- **Impact on existing codebase:**
  - Stages 1–2 and 4–7 are essentially unchanged; online GF(2) elimination works without modification.
  - **Parity:** Stays 100% deterministic across Python and C# as long as `x` is visited in increasing order and each `c` pairs with the first stored partial for `c`.
  - **Metrics & UI:** Optional counters (`partial_relations`, `combined_relations`) fit cleanly into `metrics/` and `core/verify.py`. Fits into Station 2 (Sieve) of the `Algorithm` walkthrough without changing the 6-station layout.

### Phase 2 — Self-Initializing Quadratic Sieve (`SIQS`, Spec v3b)
**Priority:** High (main ceiling breaker) · **Disruption:** High · **Expected gain:** ~45d → **55–65+ digits**

- **Why SIQS instead of plain MPQS:**
  - Single-polynomial `Q(x) = (x₀ + i)² − N` grows linearly with `i`, causing smooth-number density to collapse past ~45 digits.
  - Centered polynomials `Q(x) = (A·x + B)² − N = A · (A·x² + 2·B·x + C)` over `x ∈ [-M, M]` keep `|Q(x)| ≈ M · √(N/2)` small and flat across millions of candidates.
  - Choosing `A` as a product of `s` factor-base primes and stepping through `2^(s-1)` values of `B` via **Gray code** avoids recomputing Tonelli–Shanks roots per polynomial, making SIQS both faster and cleaner than classic MPQS.
- **Impact on existing codebase:**
  - Bumps `spec_version` to **3**.
  - Adds a `-1` sign row to `FB` (since `Q(x)` takes negative values inside `[-M, M]`).
  - Stage 3 becomes a loop over `(A, B)` polynomials with sieve half-width `M` and Gray-code root updates; `A`'s prime factors are already in `FB` and are added to each relation's exponent vector.
  - Combines directly with Phase 1 (`1LP`), compounding both gains.
  - **Parity:** Deterministic if `core/spec/algorithm.md` specifies exact `A`-tuple selection (primes near `√(√(2N)/M)`) and Gray-code `B` traversal order.
  - **Metrics & UI:** Existing `stage_ms` buckets still fit (adding a `polys` counter); `Algorithm` tab can keep the simple single-polynomial trace for small `N` and add a dedicated SIQS polynomial-switching section.
  - **Future parallelism:** Polynomials are embarrassingly parallel, setting up multi-core runs cleanly later.

### Phase 3 — Low-Level Sieve Refinements (Optional, alongside or after SIQS)
**Priority:** Medium · **Disruption:** Low · **Expected gain:** 1.2–1.5× sieve throughput

- **Small prime powers (`p², p³`):** Sieve small prime powers (`4, 8, 9, 25`, etc.) so `slack` can be tightened further with fewer false-positive trial divisions.
- **Byte-sized sieve accumulators (`uint8` / `byte[]`):** Quantize scaled logs to fit in 1 byte per cell (`LOG_SCALE` adjusted to byte range) to shrink the sieve array 4× in L1/L2 cache. Highest payoff in C# and native languages (Rust/C/Zig).
- **Skip smallest primes in inner sieve loop:** Optionally skip `p = 2, 3, 5` in the sieve array and absorb their expected contribution into `slack` (or trial-divide them directly) to cut inner-loop writes.

### Phase 4 — Scale the N-Language Matrix
**Priority:** Medium-High (best right after Spec v3 settles) · **Disruption:** Low per language

- **Native compiled baseline:** Add **Rust** (or **C/C++** / **Zig**) under `langs/` to establish a true native ceiling alongside `.NET` and `PyPy`, using the exact same `core/spec/algorithm.md`, `core/verify.py`, and `core/sweep.py --quick --merge` pipeline.
- **Library-accelerated variants:** Add a **NumPy / vectorized Python** variant (separate target from stdlib `langs/python`) to measure how far vectorized Python closes the gap to `PyPy` and `.NET`.
- **Full sweep refresh:** Re-run the 5-seed `Full sweep` after major spec milestones so the dashboard's headline ceilings and parity cards stay current.
- **Planned language targets (not built yet):** Add **Go** (`langs/go`) and **JavaScript** (`langs/js`, Node.js / V8) under `langs/` as further Spec v3 targets in the N-language matrix, alongside the built families **C**, **Rust**, **C#**, and **Python** (stdlib, NumPy, `PyPy`). Same `core/spec/algorithm.md`, `core/verify.py`, and `core/sweep.py --quick --merge` pipeline.

### Phase 5 — 60+ Digit Scaling (Defer Until Needed)
**Priority:** Low (only worthwhile past ~60–65 digits) · **Disruption:** High

- **Two Large Primes (`2LP`) + Pollard-rho / SQUFOF / ECM cofactoring:** Requires a graph/cycle-finding pass over partial-partial relations and fast cofactor splitting. High code and parity complexity; wait until `SIQS + 1LP` ceilings demand it.
- **Sparse matrix filtering + Block Lanczos / Block Wiedemann:** Our bit-packed online GF(2) is still a tiny fraction of runtime at 45–55 digits. Only needed once `|FB|` grows past ~10,000–50,000 primes (like the 80-digit `msieve` example) and GF(2) starts dominating the stage-share chart.
- **Multi-threaded polynomial sieving:** Add once single-threaded SIQS parity is locked in.

---

## 3. Summary Decision Table

| Upgrade | Target Digits | Complexity | Parity Risk | Build When |
|---|---:|---|---|---|
| **1-Large-Prime (`1LP`)** | ~48–52d | Low | Low | **Next (Spec v3a)** |
| **SIQS** | ~55–65d+ | High | Medium (needs deterministic `A`/`B` spec) | **After 1LP (Spec v3b)** |
| **Small prime powers & `byte[]` sieve** | Same (faster) | Low | Low | During or right after SIQS |
| **New languages (Rust, NumPy Python, …)** | Native ceiling | Medium | Low (uses v3 spec) | After SIQS settles |
| **Planned languages (Go, JavaScript)** | N-language matrix | Medium | Low (uses v3 spec) | Planned |
| **2LP + ECM + Block Lanczos** | 65–80d+ | Very High | High | Defer until >60d |
