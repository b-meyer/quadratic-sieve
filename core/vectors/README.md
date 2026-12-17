# Shared test vectors

`semiprimes.json` lists semiprimes N = p·q with their known prime factors. Every
language implementation should load this file and assert that it recovers {p, q}
(order-independent) for each entry, plus a non-triviality check (1 < factor < N).

Schema:

```json
{
  "vectors": [
    { "n": "10403", "p": "101", "q": "103", "bits": 14, "note": "..." }
  ]
}
```

Values are strings so arbitrary-precision implementations can parse them without
overflow. Keep this file in sync with the per-language tests; it is the canonical set.
