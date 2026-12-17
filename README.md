# QSP — Quadratic Sieve, Multi-Language

QSP implements the [Quadratic Sieve](https://en.wikipedia.org/wiki/Quadratic_sieve)
algorithm for factoring semiprimes (N = p·q, both prime). This repo is organized so
the **abstracted algorithm** lives in one shared place and each **language
implementation** sits beside it, ready to grow to N languages.

## Layout

```
qsp/
├── core/                 # Language-agnostic, shared across every implementation
│   ├── spec/
│   │   ├── algorithm.md  # The abstracted algorithm (spec_version 1): contract, 7 stages, invariants, porting checklist
│   │   └── cli.md        # The one-line-JSON CLI every language exposes
│   ├── vectors/          # Shared test vectors every language must pass
│   │   ├── semiprimes.json   # factoring vectors (tiers: fast / standard)
│   │   ├── isqrt.json
│   │   └── README.md
│   ├── langs.json        # Registry: how to run each language's CLI
│   └── verify.py         # Cross-language conformance + timing runner (stdlib only)
├── langs/                # One directory per language implementation
│   ├── csharp/           # Reference implementation (C#, .NET 8/9/10)
│   │   ├── QSP.sln
│   │   ├── src/ tests/ benchmarks/ samples/
│   │   └── README.md
│   └── python/           # Python 3.11+ port (stdlib only): qsp/ package, unittest suite, CLI
│       ├── pyproject.toml, qsp/, tests/
│       └── README.md
├── metrics/              # Recorded run snapshots that feed the dashboard
│   └── runs.json         # schema_version 1; append a run with core/verify.py --record
├── web/                  # Vite+ (vite-plus) + Vue 3 metrics dashboard (tables, charts, pipeline diagram)
├── .editorconfig         # Shared formatting rules
├── AGENTS.md / CLAUDE.md # Project metadata
└── .gitignore
```

## Adding a new language

Follow the porting checklist in [`core/spec/algorithm.md`](core/spec/algorithm.md#7-porting-checklist):

1. `mkdir -p langs/<lang>`; implement the 7 stages and guards from the spec.
2. Expose the CLI from [`core/spec/cli.md`](core/spec/cli.md) and register it in [`core/langs.json`](core/langs.json).
3. Load [`core/vectors/*.json`](core/vectors/) in the language's unit tests (never copy the data).
4. `python3 core/verify.py --lang <lang> --tier all` must pass (it also reports timings).
5. Add `langs/<lang>/README.md` and a row to the table below.

Check every registered language at once: `python3 core/verify.py` (fast tier) or
`python3 core/verify.py --tier all`.

Each language stays self-contained in its own directory; `core/` is the single
source of truth for *what* the algorithm does and *which inputs* it must handle.

## Metrics & web dashboard

Every conformance/timing run can be recorded to `metrics/runs.json` (versioned,
`schema_version: 1`) and browsed in a Vue 3 dashboard under [`web/`](web/).

**Record a run** (appends one snapshot atomically; captures commit, spec version,
machine, per-language runtime version, pass/xfail/fail counts, and per-vector
timings + factors):

```bash
python3 core/verify.py --tier all --record --note "Baseline: Python spec v1"
```

**Run the dashboard** (built with [Vite+](https://viteplus.dev) `vite-plus` + Vue 3):

```bash
cd web && npm install      # first time only
npm run dev                # or: npx vp dev   -> http://localhost:5173
npm run build              # or: npx vp build -> web/dist (self-contained)
```

The app reads `metrics/runs.json` directly (served live at `/data/runs.json` in dev,
emitted into `web/dist/data/runs.json` on build — see [`web/vite.config.ts`](web/vite.config.ts)),
so new recorded runs show up with no manual copying. Views: run selector + KPIs,
per-vector timing bars, scaling curve (time vs digit count), run-over-run history,
a conformance matrix + sortable/filterable vector table, and an SVG of the 7-stage
pipeline. It scales automatically to N languages and N historical runs.

## Implementations

| Language | Path | Status |
|----------|------|--------|
| C#       | `langs/csharp` | reference (UInt64 + BigInteger factorizers; .NET 8/9/10 benchmarks); no CLI yet, so not run by `verify.py` |
| Python   | `langs/python` | spec_version 1; stdlib only; arbitrary precision; passes all vectors via `verify.py` |

### Baseline timings (this box, single run, inner time excludes interpreter start-up)

| N | digits | Python 3.13 | C# UInt64 / BigInteger (.NET 10, throwaway harness) |
|---|---|---|---|
| `2000237000351` | 13 | 0.35 s | 0.16 s / 0.50 s |
| `100010280019171` | 15 | 0.07 s | 0.05 s / 0.16 s |
| `7944981602881637` | 16 | 3.3 s | 1.2 s / 4.7 s |
| `3000001570000187` | 16 | 0.25 s | returns (1, N) — known C# bug (`1 << Nullity` overflow) |
| `140739635773439` | 15 | 1.1 s | returns (1, N) — same bug |
| `100010000300019000209` | 21 (> 2^64) | 4.3 s | – / 7.8 s |

The whole fast tier (37 vectors incl. edge cases) takes 1.8 s wall in Python via `verify.py`
(≈0.5 s of it inside the factorizer, the rest is interpreter start-up per vector).
Timings depend on how soon smooth relations appear, so they vary a lot between N of similar size.

See [`langs/csharp/README.md`](langs/csharp/README.md) for the C# project details.
