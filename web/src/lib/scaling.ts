// Formula-only scaling math for the Algorithm page (spec v1 stage 1 + simple cost models).
// Nothing here factors anything: it evaluates closed forms for an input of d digits.

export const MIN_DIGITS = 5;
export const MAX_DIGITS = 50;
export const SPEC_ALPHA = Math.SQRT2 / 4;
export const SPEC_SCALE = 1.25;

/** ln N for a "typical" d-digit N (mid-decade, 10^(d−0.5)). */
export const lnNFromDigits = (digits: number): number => (digits - 0.5) * Math.LN10;

/** L(N) = e^√(ln N · ln ln N) */
export const bigL = (lnN: number): number => Math.exp(Math.sqrt(lnN * Math.log(lnN)));

/** The n-th prime (1-based), exact, by a small sieve. */
export function nthPrime(n: number): number {
  if (n < 1) return 2;
  const limit = Math.max(30, Math.ceil(n * (Math.log(n) + Math.log(Math.max(2, Math.log(n)))) * 1.3) + 10);
  const sieve = new Uint8Array(limit + 1);
  let count = 0;
  for (let i = 2; i <= limit; i++) {
    if (sieve[i]) continue;
    if (++count === n) return i;
    for (let j = i * i; j <= limit; j += i) sieve[j] = 1;
  }
  return limit;
}

export interface Scaled {
  digits: number;
  lnN: number;
  L: number;
  /** spec v1 B: number of primes in the factor base */
  B: number;
  /** columns after the optional QR/Legendre filter (≈ half the odd primes survive; 2 is kept) */
  fb: number;
  /** relation target: |FB| + 1 rows */
  M: number;
  /** cells in the exponent matrix */
  cells: number;
  /** spec v1 reference (no filter) */
  v1: { fb: number; M: number; cells: number };
  /** largest prime in the factor base */
  maxPrime: number;
  /** dense GF(2) elimination, in 64-bit word XORs: ≈ |FB|²·M/64 */
  elimOps: number;
  /** bytes to store the parity matrix (1 bit per cell) */
  matrixBytes: number;
}

export function scaleAt(digits: number, qr: boolean): Scaled {
  const lnN = lnNFromDigits(digits);
  const L = bigL(lnN);
  const B = Math.max(1, Math.trunc(SPEC_SCALE * Math.pow(L, SPEC_ALPHA)));
  const fb = qr ? 1 + Math.ceil((B - 1) / 2) : B;
  const M = fb + 1;
  return {
    digits,
    lnN,
    L,
    B,
    fb,
    M,
    cells: fb * M,
    v1: { fb: B, M: B + 1, cells: B * (B + 1) },
    maxPrime: nthPrime(B),
    elimOps: (fb * fb * M) / 64,
    matrixBytes: (fb * M) / 8,
  };
}

export function fmtCount(n: number): string {
  if (n < 1e4) return Math.round(n).toLocaleString();
  const units: [number, string][] = [[1e12, "trillion"], [1e9, "billion"], [1e6, "million"], [1e3, "thousand"]];
  for (const [v, name] of units) if (n >= v) return (n / v).toFixed(n / v < 10 ? 1 : 0) + " " + name;
  return String(n);
}

export function fmtBytes(b: number): string {
  if (b < 1024) return Math.ceil(b) + " B";
  if (b < 1024 * 1024) return (b / 1024).toFixed(1) + " KiB";
  return (b / 1024 / 1024).toFixed(1) + " MiB";
}

/** Rough feel for dense elimination time at ~10^9 word-XORs per second. */
export function elimFeel(ops: number): { label: string; cls: "pass" | "warn" | "fail" } {
  if (ops < 1e7) return { label: "instant", cls: "pass" };
  if (ops < 1e10) return { label: "seconds", cls: "warn" };
  return { label: "minutes or more", cls: "fail" };
}
