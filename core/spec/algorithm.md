# Quadratic Sieve — Abstracted Algorithm

This is the language-agnostic specification shared by every implementation under
`langs/`. It describes *what* each stage computes and the invariants that must hold,
not any one language's code. The C# project in `langs/csharp` is the reference
implementation (`UInt64Factorizer` for 64-bit inputs, `BigIntegerFactorizer` for
arbitrary precision).

## Goal

Given a semiprime `N = p · q` (p, q prime), recover the pair `(p, q)`.

## Stages

1. **Choose the smoothness bound B.**
   Pick a factor-base size/bound `B` as a function of `N` (sub-exponential in
   `log N`). The reference uses roughly
   `B ≈ 1.25 · exp( sqrt(ln N · ln ln N) )^(sqrt(2)/4)`.

2. **Build the factor base.**
   Collect the first `B` primes (reference) — or the primes ≤ B for which N is a
   quadratic residue (classic optimization, optional). Call this `FB`.

3. **Sieve for smooth relations (Gödel relations).**
   For `k = ceil(sqrt(N)), k+1, …`, compute `r = k² mod N`. Trial-divide `r` by the
   factor base. If `r` is **B-smooth** (fully factors over `FB`), record a relation
   `(k, r, e)` where `e[i]` is the exponent of `FB[i]` in `r`. Collect at least
   `|FB| + 1` relations so the exponent system is guaranteed to have a dependency.

4. **Form the exponent matrix mod 2.**
   Build a matrix whose column `j` is relation `j`'s exponent vector reduced mod 2.
   A set of relations whose exponent vectors sum to the zero vector (mod 2) yields a
   congruence of squares.

5. **Linear algebra over GF(2).**
   Reduce the matrix (Gaussian elimination / RREF over GF(2)) to find null-space
   vectors — subsets `S` of relations whose combined exponent vector is even in every
   coordinate.

6. **Build a congruence of squares.**
   For a dependency `S`: let `X = Π_{j∈S} k_j mod N` and
   `Y = sqrt( Π_{j∈S} r_j ) mod N` (the product is a perfect square by construction).
   Then `X² ≡ Y² (mod N)`.

7. **Extract a factor.**
   Compute `d = gcd(X − Y, N)`. If `1 < d < N`, then `d` is a non-trivial factor and
   `N/d` is the other; return `(d, N/d)`. Otherwise try the next dependency.

## Invariants (what every implementation must guarantee)

- Output `(p, q)` satisfies `p · q == N` exactly.
- Both factors are non-trivial: `1 < p < N` and `1 < q < N`.
- Result is order-independent — `(p, q)` and `(q, p)` are both acceptable.
- Must pass every vector in `../vectors/semiprimes.json`.

## Notes / future work

- The reference factor base uses the first B primes; switching to the quadratic-residue
  factor base (only primes where N is a QR mod p) is a standard speedup.
- Large inputs need multiple dependencies and retry logic (stage 7 loop).
- When you change any stage here, update the affected `langs/<lang>` implementation(s)
  and, if the inputs change, `../vectors/semiprimes.json`, in the same commit.
