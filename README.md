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
│   └── csharp/           # Reference implementation (C#, .NET 8/9/10)
│       ├── QSP.sln
│       ├── src/ tests/ benchmarks/ samples/
│       └── README.md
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

## Implementations

| Language | Path | Status |
|----------|------|--------|
| C#       | `langs/csharp` | reference (UInt64 + BigInteger factorizers; .NET 8/9/10 benchmarks) |

See [`langs/csharp/README.md`](langs/csharp/README.md) for the C# project details.
