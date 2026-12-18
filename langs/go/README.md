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

`--version` (or `-V`) prints the Go toolchain that compiled the binary, e.g. `go1.27.3` (`go1.27.3 (pgo)` for the PGO build).

## Variants

Every variant compiles the identical `main.go`; only the Go toolchain (and, for `1.27-pgo`, the PGO profile) differs.
`./build.sh all` builds each variant whose toolchain is installed into `bin/qsp-cli-<variant>` and skips the rest.

| Target | Toolchain | Output |
|---|---|---|
| `go-1.22` … `go-1.26` | `~/.local/share/qsp-runtimes/go-1.xx/bin/go` (installed by `./scripts/setup-runtimes.sh`) | `bin/qsp-cli-1.22` … `bin/qsp-cli-1.26` |
| `go-1.27` (headline) | base-image Go 1.27 (`/usr/local/go/bin/go`) | `bin/qsp-cli-1.27` |
| `go-1.27-pgo` | base-image Go 1.27, `-pgo=pgo/qsp.pgo` | `bin/qsp-cli-1.27-pgo` |

The PGO profile `pgo/qsp.pgo` is a CPU profile of `pgo_profile_test.go` factoring the `core/vectors/sweep.json`
vectors from 12 to 39 digits; regenerate it with `./build.sh pgo-profile`.
