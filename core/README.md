# core/ — shared, language-agnostic parts

This directory is the single source of truth shared by every language implementation
under `langs/`. It contains no runnable code — only the abstracted algorithm and the
test data every implementation must satisfy.

- **`spec/algorithm.md`** — the abstracted Quadratic Sieve algorithm: stages,
  pseudocode, and invariants, independent of any language. Track algorithm changes
  here first, then port them into each `langs/<lang>`.
- **`vectors/semiprimes.json`** — shared test vectors (N and its two prime factors).
  Every language's test suite should load these and verify it factors each N.

When the algorithm changes, update `spec/` (and `vectors/` if inputs change) in the
same commit as the implementation(s), so history shows the abstract change alongside
the concrete ports.
