# Rust QSP (Spec v3)

Native compiled Rust implementation of the Quadratic Sieve specification (`core/spec/algorithm.md`, `spec_version: 3`):

- Stage-0 guards (13-base Miller-Rabin, even check, small prime trial division < 100, exact perfect-square check)
- SIQS (Contini Gray-code B updates, deterministic A-tuple selection, `-1` sign row)
- One Large Prime variation (`LP_MULTIPLIER = 30`, hub/star pairing)
- Phase 3 `u8` byte sieve (`LOG_SCALE = 2`, stepping down to `1` at `log2(q_ref) >= 115`) and small-prime skipping (`p <= 29` when `s > 0` and `B >= 500`)
- Bit-packed `Vec<u64>` online GF(2) elimination
- `i128` polynomial evaluation and `u64`/`u128` trial-division fast paths with arbitrary-precision `num-bigint` fallback

## Build & Test

```bash
cargo build --release
cargo test --release
./target/release/qsp-cli 10403
```
