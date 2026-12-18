# Go QSP (Spec v3)

Pure Go (standard library only, `math/big`) implementation of the Quadratic Sieve specification (`core/spec/algorithm.md`, `spec_version: 3`):

- Stage-0 guards (13-base Miller-Rabin, even check, small prime trial division < 100, exact perfect-square check)
- SIQS (Contini Gray-code B updates, deterministic A-tuple selection, `-1` sign row)
- One Large Prime variation (`LP_MULTIPLIER = 30`, hub/star pairing)
- Phase 3 `[]byte` byte sieve (`LOG_SCALE = 2`, stepping down to `1` at `log2(q_ref) >= 115`) and small-prime skipping (`p <= 29` when `s > 0` and `B >= 500`)
- Bit-packed `math/big` online GF(2) elimination and the full CLI contract (`<N>`, stdin, `--batch`)

## Build & Run

```bash
./build.sh            # or: go build -ldflags="-s -w" -o bin/qsp-cli .
./bin/qsp-cli 10403
printf '10403\n15\n' | ./bin/qsp-cli --batch
```
