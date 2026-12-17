# Shared test vectors

Every language's unit tests and `core/verify.py` consume these files directly; there
is no per-language copy of the data.

## `semiprimes.json`

```json
{ "spec_version": 2, "tiers": {...},
  "vectors": [ { "id": "semiprime-10403", "n": "10403", "kind": "semiprime",
                 "tier": "fast", "expect": "factored", "p": "101", "q": "103",
                 "bits": 14, "note": "..." } ] }
```

| field | meaning |
|---|---|
| `n` | input, a decimal string (kept as text so any integer width works; may be invalid on purpose) |
| `kind` | `semiprime`, `prime`, `even_composite`, `perfect_square`, `invalid` |
| `tier` | `fast` (CI default, whole tier ≈ seconds) or `standard` (heavier; may take seconds each) |
| `expect` | `factored` → `p·q = n`, `1<p,q<n`; `prime` → result `{1, n}`; `invalid` → input rejected |
| `p`, `q` | expected factors (compare as an unordered pair). Absent with `any_split: true` = any non-trivial split is accepted |
| `known_failures` | optional `{ "<lang>": "reason" }`: documented non-conformance; reported as XFAIL rather than FAIL (none in spec v2: all 44 vectors are real PASS vectors) |

Provenance: `10403`, `14351` and `7944981602881637` come from the C# tests/benchmarks;
all others were added to cover the edge cases listed in `../spec/algorithm.md` and
were cross-checked against the C# reference where it terminates.

## `isqrt.json`

`{ "value": "99", "isqrt": "9" }` or `{ "value": "-1", "error": "negative" }`
(from C# `BigIntegerMathTests`, plus large values).
