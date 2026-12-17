# core/ — shared, language-agnostic parts

The single source of truth for every implementation under `langs/`. The only runnable
code here is the conformance runner.

| file | purpose |
|---|---|
| `spec/algorithm.md` | The abstracted Quadratic Sieve (`spec_version: 1`): contract, prime-source abstraction, 7 stages, invariants, edge cases, reference deviations, porting checklist |
| `spec/cli.md` | The tiny CLI every language exposes (`<cmd> <N>` → one JSON line) |
| `vectors/semiprimes.json` | Conformance vectors (semiprimes, primes, even composites, squares, invalid input) in `fast` and `standard` tiers |
| `vectors/isqrt.json` | Integer square-root vectors |
| `langs.json` | Registry mapping a language name to its CLI command |
| `verify.py` | Runs every registered CLI against the vectors; checks results and prints timings |

```
python3 core/verify.py                                # all registered languages, fast tier
python3 core/verify.py --lang python --tier all       # one language, all vectors
python3 core/verify.py --tier standard --json t.json  # heavy vectors, machine-readable timings
```

When the algorithm changes, update `spec/` (bump `spec_version`), then `vectors/` if the
inputs change, then every language, ideally in one commit so history shows the abstract
change next to the concrete ports.
