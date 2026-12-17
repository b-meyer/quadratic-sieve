# CLI contract (spec_version 1)

Each language provides one command that factors a single integer. The command and
working directory are registered in [`../langs.json`](../langs.json).

```
<command> <N>        # N as a decimal string argument
echo <N> | <command> # or on stdin when no argument is given
```

Standard output is **one line of JSON**:

| status | exit code | fields |
|---|---|---|
| `factored` | 0 | `n`, `p`, `q`, `elapsed_ms` — `p·q = n`, `1 < p,q < n` |
| `prime` | 0 | `n`, `p` = `"1"`, `q` = `n`, `elapsed_ms` |
| `invalid` | 2 | `n` (the raw input), `error` |
| `failed` | 1 | `n`, `error` |

- Integers are decimal **strings**. `elapsed_ms` is a number measured inside the
  process around parse + factor (excluding interpreter/runtime start-up).
- Accepted input: optional surrounding whitespace, optional `-`, ASCII digits only.
- Diagnostics go to stderr; stdout carries only the JSON line.
