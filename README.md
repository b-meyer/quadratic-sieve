# QSP — Quadratic Sieve, Multi-Language

QSP implements the [Quadratic Sieve](https://en.wikipedia.org/wiki/Quadratic_sieve)
algorithm for factoring semiprimes (N = p·q, both prime). This repo is organized so
the **abstracted algorithm** lives in one shared place and each **language
implementation** sits beside it, ready to grow to N languages.

## Layout

```
qsp/
├── core/                 # Language-agnostic, shared across every implementation
│   ├── spec/             # The abstracted algorithm (pseudocode, stages, invariants)
│   │   └── algorithm.md
│   └── vectors/          # Shared test vectors every language must pass
│       ├── semiprimes.json
│       └── README.md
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

1. `mkdir -p langs/<lang>` and build the implementation there.
2. Implement the stages described in [`core/spec/algorithm.md`](core/spec/algorithm.md).
3. Make it pass every vector in [`core/vectors/semiprimes.json`](core/vectors/semiprimes.json).
4. Add a `langs/<lang>/README.md` with build/run/test instructions.

Each language stays self-contained in its own directory; `core/` is the single
source of truth for *what* the algorithm does and *which inputs* it must handle.

## Implementations

| Language | Path | Status |
|----------|------|--------|
| C#       | `langs/csharp` | reference (UInt64 + BigInteger factorizers; .NET 8/9/10 benchmarks) |

See [`langs/csharp/README.md`](langs/csharp/README.md) for the C# project details.
