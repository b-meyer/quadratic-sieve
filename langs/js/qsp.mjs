#!/usr/bin/env node
// QSP — Quadratic Sieve Portable (Spec v4: SIQS + 1LP + parameter table + sparse relations) in pure JavaScript (Node.js, Bun, Deno).
// Port of langs/python/qsp (zero dependencies; native BigInt). CLI: core/spec/cli.md.

import { readFileSync } from "node:fs";
import { createInterface } from "node:readline";
import { pathToFileURL } from "node:url";

// ---------------------------------------------------------------------------
// Integer helpers
// ---------------------------------------------------------------------------
const absB = (a) => (a < 0n ? -a : a);

function modB(a, m) {
  const r = a % m;
  return r < 0n ? r + m : r;
}

function gcdB(a, b) {
  a = absB(a);
  b = absB(b);
  while (b !== 0n) {
    const t = a % b;
    a = b;
    b = t;
  }
  return a;
}

function isqrtB(n) {
  if (n < 2n) return n;
  let x = 1n << BigInt(Math.ceil(bitLength(n) / 2));
  for (;;) {
    const y = (x + n / x) >> 1n;
    if (y >= x) return x;
    x = y;
  }
}

function bitLength(n) {
  if (n < 0n) n = -n;
  if (n === 0n) return 0;
  let bits = 0;
  // Coarse steps first for large values.
  while (n >= 1n << 32n) {
    n >>= 32n;
    bits += 32;
  }
  while (n > 0n) {
    n >>= 1n;
    bits++;
  }
  return bits;
}

const MR_BASES = [2n, 3n, 5n, 7n, 11n, 13n, 17n, 19n, 23n, 29n, 31n, 37n, 41n];

function powMod(b, e, m) {
  let r = 1n;
  b = modB(b, m);
  while (e > 0n) {
    if (e & 1n) r = (r * b) % m;
    b = (b * b) % m;
    e >>= 1n;
  }
  return r;
}

function isProbablePrime(n) {
  if (n < 2n) return false;
  for (const p of MR_BASES) {
    if (n % p === 0n) return n === p;
  }
  let d = n - 1n;
  let s = 0;
  while (d % 2n === 0n) {
    d /= 2n;
    s++;
  }
  for (const a of MR_BASES) {
    let x = powMod(a, d, n);
    if (x === 1n || x === n - 1n) continue;
    let composite = true;
    for (let i = 0; i < s - 1; i++) {
      x = (x * x) % n;
      if (x === n - 1n) {
        composite = false;
        break;
      }
    }
    if (composite) return false;
  }
  return true;
}

function primesUpto(limit) {
  if (limit < 2) return [];
  const flags = new Uint8Array(limit + 1).fill(1);
  flags[0] = flags[1] = 0;
  for (let i = 2; i * i <= limit; i++) {
    if (flags[i]) for (let j = i * i; j <= limit; j += i) flags[j] = 0;
  }
  const out = [];
  for (let i = 2; i <= limit; i++) if (flags[i]) out.push(i);
  return out;
}

const SMALL_PRIMES = primesUpto(99);

function smallestSmallFactor(n) {
  for (const p of SMALL_PRIMES) {
    if (BigInt(p) >= n) return null;
    if (n % BigInt(p) === 0n) return p;
  }
  return null;
}

function sqrtModPrime(a, p) {
  const P = BigInt(p);
  a = modB(a, P);
  if (a === 0n) return 0;
  if (powMod(a, (P - 1n) / 2n, P) !== 1n) return null;
  if (p % 4 === 3) return Number(powMod(a, (P + 1n) / 4n, P));
  let q = P - 1n;
  let s = 0;
  while (q % 2n === 0n) {
    q /= 2n;
    s++;
  }
  let z = 2n;
  while (powMod(z, (P - 1n) / 2n, P) !== P - 1n) z += 1n;
  let m = s;
  let c = powMod(z, q, P);
  let t = powMod(a, q, P);
  let r = powMod(a, (q + 1n) / 2n, P);
  while (t !== 1n) {
    let i = 0;
    let t2 = t;
    while (t2 !== 1n) {
      t2 = (t2 * t2) % P;
      i++;
    }
    const b = powMod(c, 1n << BigInt(m - i - 1), P);
    m = i;
    c = (b * b) % P;
    t = (t * c) % P;
    r = (r * b) % P;
  }
  return Number(r);
}

/** Natural log of a positive BigInt with full f64 precision (mirrors Rust biguint_ln). */
function lnBig(n) {
  const bits = bitLength(n);
  if (bits <= 1020) return Math.log(Number(n));
  const shift = bits - 64;
  const top = Number(n >> BigInt(shift));
  return Math.log(top) + shift * Math.LN2;
}

/** Python round(): round-half-to-even. */
function roundHalfEven(x) {
  const f = Math.floor(x);
  const diff = x - f;
  if (diff > 0.5) return f + 1;
  if (diff < 0.5) return f;
  return f % 2 === 0 ? f : f + 1;
}

function bisectLeft(a, x, lo, hi) {
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (BigInt(a[mid]) < x) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}

function bisectRight(a, x) {
  let lo = 0;
  let hi = a.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (x < a[mid]) hi = mid;
    else lo = mid + 1;
  }
  return lo;
}

/** Lexicographic k-combinations of array items (itertools.combinations order). */
function* combinations(items, k) {
  const n = items.length;
  if (k === 0) {
    yield [];
    return;
  }
  if (k > n) return;
  const idx = Array.from({ length: k }, (_, i) => i);
  for (;;) {
    yield idx.map((i) => items[i]);
    let i = k - 1;
    while (i >= 0 && idx[i] === n - k + i) i--;
    if (i < 0) return;
    idx[i]++;
    for (let j = i + 1; j < k; j++) idx[j] = idx[j - 1] + 1;
  }
}

// ---------------------------------------------------------------------------
// Profiling
// ---------------------------------------------------------------------------
const STAGES = ["guards", "factor_base", "sieve", "gf2", "extract"];

class Profile {
  constructor() {
    this.ms = Object.fromEntries(STAGES.map((s) => [s, 0]));
    this.beginAttempt(0);
  }
  add(stage, t0) {
    this.ms[stage] += performance.now() - t0;
  }
  beginAttempt(bound) {
    this.B = bound;
    this.fb_size = 0;
    this.relations = 0;
    this.deps_tried = 0;
    this.partial_relations = 0;
    this.combined_relations = 0;
    this.polys = 0;
  }
  toStats() {
    const round = (v, d) => Number(v.toFixed(d));
    return {
      stage_ms: Object.fromEntries(STAGES.map((s) => [s, round(this.ms[s], 6)])),
      counters: {
        B: this.B,
        fb_size: this.fb_size,
        relations: this.relations,
        deps_tried: this.deps_tried,
        partial_relations: this.partial_relations,
        combined_relations: this.combined_relations,
        polys: this.polys,
      },
    };
  }
}

// ---------------------------------------------------------------------------
// SIQS + 1LP engine (langs/python/qsp/sieve.py)
// ---------------------------------------------------------------------------
const MIN_BOUND = 30;
const BOUND_FACTOR = 1.0;
// Spec v5 crossover: below 50d use Spec v3 formula + adaptive 2x doubling; at 50d+ use Spec v4 table.
// Measured on Full sweep: v4 table is 1.4-2.3x slower at 45-48d (smaller FB needs 3-4x more polys)
// while winning decisively at 50d+ (+3 to +8 digits on Max across all 6 families).
const TABLE_MIN_DIGITS = 50;
const MAX_BOUND_DOUBLINGS = 10;
const MAX_SIEVE_EXTENSIONS = 64;
const EXTRA_SLACK_BITS = 4.0;
const SLACK_FACTOR = 1.1;
const LOG_SCALE = 2;
const LOG_SCALE_FALLBACK_BITS = 115;
const SIEVE_SKIP_MAX = 29;
const SIEVE_SKIP_MIN_BOUND = 500;
const LP_MULTIPLIER = 30;
const LP_SLACK_FACTOR = 0;
const REL_SURPLUS = 32;
const A_MIN_PRIME = 31;
const A_IDEAL_PRIME = 2000;
const A_MAX_FACTORS = 12;
const MAX_COMBINATION_WEIGHT = 3;
const MAX_COMBINATIONS_PER_DEPENDENCY = 256;

// Spec v4 deterministic SIQS parameter table: [digits, B, M, lp_multiplier, rel_surplus]
const PARAM_TABLE = [
  [3, 30, 2048, 30, 32],
  [12, 120, 2048, 30, 32],
  [15, 270, 4096, 30, 32],
  [18, 360, 4096, 40, 32],
  [21, 520, 4096, 40, 32],
  [24, 930, 8192, 40, 32],
  [27, 1500, 8192, 40, 32],
  [30, 2400, 16384, 50, 32],
  [36, 5700, 16384, 50, 32],
  [40, 10000, 32768, 50, 32],
  [45, 18000, 65536, 50, 32],
  [50, 28000, 65536, 50, 32],
  [55, 48000, 65536, 50, 32],
  [60, 80000, 131072, 60, 32],
  [65, 145000, 131072, 60, 32],
  [70, 280000, 196608, 70, 32],
];

class FactorFound extends Error {
  constructor(d) {
    super("factor found");
    this.divisor = d;
  }
}
class FactorizationFailed extends Error {}
class InvalidInput extends Error {}

function decimalDigits(n) {
  return n.toString().length;
}

function v3PrimeBound(n) {
  const lnN = lnBig(n);
  return Math.max(MIN_BOUND, Math.ceil(BOUND_FACTOR * Math.exp(0.5 * Math.sqrt(lnN * Math.log(lnN)))));
}

function v3SieveHalfWidth(n) {
  const bits = bitLength(n);
  if (bits <= 40) return 2048;
  if (bits <= 64) return 4096;
  if (bits <= 96) return 8192;
  if (bits <= 120) return 16384;
  if (bits <= 145) return 32768;
  return 65536;
}

function sieveParamsForDigits(digits) {
  if (digits <= PARAM_TABLE[0][0]) {
    const [, bound, halfWidth, lpMultiplier, relSurplus] = PARAM_TABLE[0];
    return { bound, halfWidth, lpMultiplier, relSurplus, maxSieveExtensions: MAX_SIEVE_EXTENSIONS };
  }
  const [lastD, lastB, lastM, lastLp, lastRs] = PARAM_TABLE[PARAM_TABLE.length - 1];
  if (digits >= lastD) {
    let b = lastB;
    for (let i = 0; i < digits - lastD; i++) {
      b = Math.floor((b * 115) / 100);
    }
    return { bound: b, halfWidth: lastM, lpMultiplier: lastLp, relSurplus: lastRs, maxSieveExtensions: MAX_SIEVE_EXTENSIONS };
  }
  for (let i = 0; i < PARAM_TABLE.length - 1; i++) {
    const [d0, b0, m0, lp0, rs0] = PARAM_TABLE[i];
    const [d1, b1] = PARAM_TABLE[i + 1];
    if (d0 <= digits && digits < d1) {
      const bound = b0 + Math.floor(((b1 - b0) * (digits - d0)) / (d1 - d0));
      return { bound, halfWidth: m0, lpMultiplier: lp0, relSurplus: rs0, maxSieveExtensions: MAX_SIEVE_EXTENSIONS };
    }
  }
  return { bound: lastB, halfWidth: lastM, lpMultiplier: lastLp, relSurplus: lastRs, maxSieveExtensions: MAX_SIEVE_EXTENSIONS };
}

function sieveParams(n) {
  const digits = decimalDigits(n);
  if (digits < TABLE_MIN_DIGITS) {
    return {
      bound: v3PrimeBound(n),
      halfWidth: v3SieveHalfWidth(n),
      lpMultiplier: LP_MULTIPLIER,
      relSurplus: REL_SURPLUS,
      maxSieveExtensions: 1,
    };
  }
  return sieveParamsForDigits(digits);
}

function intNthRoot(value, n) {
  if (value <= 1n || n <= 1) return value;
  let lo = 1n;
  let hi = 1n << BigInt(Math.ceil(bitLength(value) / n));
  const N = BigInt(n);
  while (lo < hi) {
    const mid = (lo + hi + 1n) / 2n;
    if (mid ** N <= value) lo = mid;
    else hi = mid - 1n;
  }
  return lo;
}

function chooseS(primes, aTarget) {
  const hiIdx = primes.length - 1;
  if (hiIdx < 2 || aTarget < BigInt(primes[1] * primes[2])) return [0, 1, hiIdx];
  let loIdx = bisectLeft(primes, BigInt(A_MIN_PRIME), 1, primes.length);
  if (hiIdx - loIdx + 1 < 2) loIdx = 1;
  const maxS = Math.min(A_MAX_FACTORS, hiIdx - loIdx + 1);
  const qCap = BigInt(Math.min(Math.max(A_IDEAL_PRIME, primes[loIdx]), primes[hiIdx]));
  let s = 2;
  while (s < maxS && qCap ** BigInt(s) < aTarget) s++;
  const loP = BigInt(primes[loIdx]);
  while (s > 2 && loP ** BigInt(s) > aTarget) s--;
  return [s, loIdx, hiIdx];
}

function nearestIndex(primes, target, loIdx, hiIdx) {
  const pos = bisectLeft(primes, target, loIdx, hiIdx + 1);
  if (pos <= loIdx) return loIdx;
  if (pos > hiIdx) return hiIdx;
  if (target - BigInt(primes[pos - 1]) <= BigInt(primes[pos]) - target) return pos - 1;
  return pos;
}

function* iterATuples(primes, aTarget, s, loIdx, hiIdx) {
  const qIdeal = intNthRoot(aTarget, s);
  const mid = nearestIndex(primes, qIdeal, loIdx, hiIdx);
  const pool = [mid];
  let step = 1;
  while (mid + step <= hiIdx || mid - step >= loIdx) {
    if (mid + step <= hiIdx) pool.push(mid + step);
    if (mid - step >= loIdx) pool.push(mid - step);
    step++;
  }
  const seen = new Set();
  const prefixLen = s - 1;
  for (let maxPos = prefixLen - 1; maxPos < pool.length; maxPos++) {
    const anchor = pool[maxPos];
    for (const head of combinations(pool.slice(0, maxPos), prefixLen - 1)) {
      const prefix = [...head, anchor];
      let prod = 1n;
      for (const idx of prefix) prod *= BigInt(primes[idx]);
      const qLast = aTarget / prod > 1n ? aTarget / prod : 1n;
      const near = nearestIndex(primes, qLast, loIdx, hiIdx);
      let lastIdx = -1;
      if (!prefix.includes(near)) {
        lastIdx = near;
      } else {
        let d = 1;
        while (near + d <= hiIdx || near - d >= loIdx) {
          if (near + d <= hiIdx && !prefix.includes(near + d)) {
            lastIdx = near + d;
            break;
          }
          if (near - d >= loIdx && !prefix.includes(near - d)) {
            lastIdx = near - d;
            break;
          }
          d++;
        }
      }
      if (lastIdx < 0) continue;
      const cand = [...prefix, lastIdx].sort((a, b) => a - b);
      const key = cand.join(",");
      if (!seen.has(key)) {
        seen.add(key);
        yield cand;
      }
    }
  }
}

function buildFactorBase(n, bound) {
  const primes = [];
  const roots = [];
  for (const p of primesUpto(bound)) {
    const P = BigInt(p);
    if (n % P === 0n) throw new FactorFound(P);
    if (p === 2) {
      primes.push(2);
      roots.push(1);
      continue;
    }
    const r = sqrtModPrime(n, p);
    if (r !== null) {
      primes.push(p);
      roots.push(r);
    }
  }
  return [primes, roots];
}

const logScaleFor = (log2q) => (log2q < LOG_SCALE_FALLBACK_BITS ? LOG_SCALE : 1);
const scaledLogs = (primes, scale) => primes.map((p) => roundHalfEven(Math.log2(p) * scale));

function sieveStartIndex(primes, bound, s) {
  if (s === 0 || bound < SIEVE_SKIP_MIN_BOUND) return 0;
  return bisectRight(primes, SIEVE_SKIP_MAX);
}

function lpBound(bound, lpMultiplier = LP_MULTIPLIER) {
  if (lpMultiplier <= 0) return 0n;
  const b = BigInt(bound);
  const b2 = b * b;
  const mb = BigInt(lpMultiplier) * b;
  return b2 < mb ? b2 : mb;
}

function lpSlackUnits(bound, scale, lpMultiplier = LP_MULTIPLIER) {
  const limit = lpBound(bound, lpMultiplier);
  if (limit === 0n) return 0;
  return Math.floor((LP_SLACK_FACTOR * bitLength(limit / BigInt(bound)) * scale) / 100);
}

function sievePoly(length, primes, logs, soln1, soln2, threshold, startK) {
  const acc = new Uint8Array(length);
  for (let k = startK; k < primes.length; k++) {
    const r1 = soln1[k];
    if (r1 < 0) continue;
    const p = primes[k];
    const lp = logs[k];
    if (p === 2) {
      for (let pos = r1; pos < length; pos += 2) acc[pos] += lp;
      continue;
    }
    for (let pos = r1; pos < length; pos += p) acc[pos] += lp;
    const r2 = soln2[k];
    for (let pos = r2; pos < length; pos += p) acc[pos] += lp;
  }
  const hits = [];
  for (let i = 0; i < length; i++) if (acc[i] >= threshold) hits.push(i);
  return hits;
}

function factorWithCofactor(q, primes, primorial, limit) {
  let g = gcdB(q, primorial);
  let rest = q;
  while (g > 1n) {
    rest /= g;
    g = gcdB(rest, g);
  }
  if (rest !== 1n && rest > limit) return null;
  let left = q / rest;
  const pairs = [];
  for (let i = 0; i < primes.length; i++) {
    if (left === 1n) break;
    const p = BigInt(primes[i]);
    if (left % p === 0n) {
      let e = 1;
      left /= p;
      while (left % p === 0n) {
        e++;
        left /= p;
      }
      pairs.push(i + 1, e);
    }
  }
  return [pairs, rest];
}

function mergeRelationExps(signBit, primePairs, aIndices) {
  const np = primePairs.length;
  const na = aIndices.length;
  const buf = new Int32Array((signBit ? 2 : 0) + np + na * 2);
  let out = 0;
  if (signBit) {
    buf[out++] = 0;
    buf[out++] = 1;
  }
  let i = 0;
  let j = 0;
  while (i < np && j < na) {
    const pi = primePairs[i];
    const pe = primePairs[i + 1];
    const ai = aIndices[j] + 1;
    if (pi < ai) {
      buf[out++] = pi;
      buf[out++] = pe;
      i += 2;
    } else if (ai < pi) {
      buf[out++] = ai;
      buf[out++] = 1;
      j++;
    } else {
      buf[out++] = pi;
      buf[out++] = pe + 1;
      i += 2;
      j++;
    }
  }
  while (i < np) {
    buf[out++] = primePairs[i++];
    buf[out++] = primePairs[i++];
  }
  while (j < na) {
    buf[out++] = aIndices[j++] + 1;
    buf[out++] = 1;
  }
  return out === buf.length ? buf : buf.slice(0, out);
}

function mergeSparse(a, b) {
  const na = a.length;
  const nb = b.length;
  const buf = new Int32Array(na + nb);
  let out = 0;
  let i = 0;
  let j = 0;
  while (i < na && j < nb) {
    const ai = a[i];
    const bi = b[j];
    if (ai < bi) {
      buf[out++] = ai;
      buf[out++] = a[i + 1];
      i += 2;
    } else if (bi < ai) {
      buf[out++] = bi;
      buf[out++] = b[j + 1];
      j += 2;
    } else {
      buf[out++] = ai;
      buf[out++] = a[i + 1] + b[j + 1];
      i += 2;
      j += 2;
    }
  }
  while (i < na) {
    buf[out++] = a[i++];
    buf[out++] = a[i++];
  }
  while (j < nb) {
    buf[out++] = b[j++];
    buf[out++] = b[j++];
  }
  return out === buf.length ? buf : buf.slice(0, out);
}

function pairPartial(n, hubs, x, exps, c) {
  const key = c.toString();
  const hub = hubs.get(key);
  if (hub === undefined) {
    hubs.set(key, { k: x, exps, cofactor: c });
    return null;
  }
  return {
    k: (hub.k * x) % n,
    exps: mergeSparse(hub.exps, exps),
    cofactor: c,
  };
}

function parity(exps) {
  let mask = 0n;
  for (let i = 0; i < exps.length; i += 2) {
    if (exps[i + 1] & 1) mask |= 1n << BigInt(exps[i]);
  }
  return mask;
}

function squarePair(n, primes, relations, dependency) {
  let x = 1n;
  let y = 1n;
  const totals = new Int32Array(primes.length + 1);
  let j = 0;
  let rest = dependency;
  while (rest !== 0n) {
    if (rest & 1n) {
      const rel = relations[j];
      x = (x * rel.k) % n;
      if (rel.cofactor !== 1n) y = (y * rel.cofactor) % n;
      const ex = rel.exps;
      for (let i = 0; i < ex.length; i += 2) totals[ex[i]] += ex[i + 1];
    }
    rest >>= 1n;
    j++;
  }
  for (let k = 0; k < primes.length; k++) {
    const t = totals[k + 1];
    if (t) y = (y * powMod(BigInt(primes[k]), BigInt(t >> 1), n)) % n;
  }
  return [x, y];
}

function split(n, x, y) {
  for (const d of [gcdB(absB(x - y), n), gcdB(x + y, n)]) {
    if (d !== 1n && d !== n) return d;
  }
  return null;
}

class IncrementalBasis {
  constructor() {
    this.rows = new Map();
    this.count = 0;
  }
  add(parityMask) {
    let history = 1n << BigInt(this.count);
    this.count++;
    let parity = parityMask;
    while (parity !== 0n) {
      const pivot = bitLength(parity) - 1;
      const row = this.rows.get(pivot);
      if (row === undefined) {
        this.rows.set(pivot, [parity, history]);
        return null;
      }
      parity ^= row[0];
      history ^= row[1];
    }
    return history;
  }
}

function modInvPrime(a, p) {
  // a^(p-2) mod p
  return powMod(a, BigInt(p - 2), BigInt(p));
}

function initAPolynomial(m, primes, roots, aIndices) {
  const s = aIndices.length;
  let a = 1n;
  for (const idx of aIndices) a *= BigInt(primes[idx]);
  const bList = [];
  for (const idx of aIndices) {
    const q = primes[idx];
    const tq = BigInt(roots[idx]);
    const al = a / BigInt(q);
    let gamma = (tq * modInvPrime(al % BigInt(q), q)) % BigInt(q);
    if (gamma > BigInt(q >> 1)) gamma = BigInt(q) - gamma;
    bList.push(al * gamma);
  }
  let b = 0n;
  for (const v of bList) b += v;

  const aSet = new Set(aIndices);
  const np = primes.length;
  const soln1 = new Array(np).fill(-1);
  const soln2 = new Array(np).fill(-1);
  const bAinv = Array.from({ length: s }, () => new Array(np).fill(0));
  const M = BigInt(m);

  for (let k = 0; k < np; k++) {
    if (aSet.has(k)) continue;
    const p = primes[k];
    if (p === 2) {
      soln1[k] = Number((1n - b + M) & 1n);
      soln2[k] = soln1[k];
      continue;
    }
    const P = BigInt(p);
    const aInv = modInvPrime(a % P, p);
    const tp = BigInt(roots[k]);
    const bMod = modB(b, P);
    soln1[k] = Number(modB(aInv * (tp - bMod) + M, P));
    soln2[k] = Number(modB(aInv * (-tp - bMod) + M, P));
    for (let l = 1; l < s; l++) {
      bAinv[l][k] = Number((2n * modB(bList[l], P) * aInv) % P);
    }
  }
  return [a, b, bList, soln1, soln2, bAinv];
}

function processPolyHits(n, a, b, c, m, aIndices, hits, primes, primorial, limit, hubs, seenLhs, relations, basis, dependencies, prof) {
  const M = BigInt(m);
  for (const i of hits) {
    let t0 = performance.now();
    const x = BigInt(i) - M;
    const qVal = (a * x + 2n * b) * x + c;
    if (qVal === 0n) {
      prof.add("sieve", t0);
      continue;
    }
    const signBit = qVal < 0n ? 1 : 0;
    const qAbs = signBit ? -qVal : qVal;
    const found = factorWithCofactor(qAbs, primes, primorial, limit);
    if (found === null) {
      prof.add("sieve", t0);
      continue;
    }
    const [primePairs, cof] = found;
    let exps = mergeRelationExps(signBit, primePairs, aIndices);
    const lhs = modB(a * x + b, n);
    const canon = lhs <= n - lhs ? lhs : n - lhs;
    const ckey = canon.toString();
    if (seenLhs.has(ckey)) {
      prof.add("sieve", t0);
      continue;
    }
    seenLhs.add(ckey);
    let rel;
    if (cof === 1n) {
      rel = { k: lhs, exps, cofactor: 1n };
    } else {
      prof.partial_relations++;
      const paired = pairPartial(n, hubs, lhs, exps, cof);
      if (paired === null) {
        prof.add("sieve", t0);
        continue;
      }
      rel = paired;
      exps = rel.exps;
      prof.combined_relations++;
    }
    relations.push(rel);
    const par = parity(exps);
    prof.relations = relations.length;
    prof.add("sieve", t0);
    t0 = performance.now();
    const dep = basis.add(par);
    prof.add("gf2", t0);
    if (dep === null) continue;
    t0 = performance.now();
    const d = testDependency(n, primes, relations, dep, dependencies, prof);
    prof.add("extract", t0);
    if (d !== null) return d;
  }
  return null;
}

function testDependency(n, primes, relations, dep, earlier, prof) {
  const candidates = [dep];
  for (let weight = 1; weight < MAX_COMBINATION_WEIGHT; weight++) {
    let taken = 0;
    const range = Array.from({ length: earlier.length }, (_, i) => i);
    for (const combo of combinations(range, weight)) {
      let v = dep;
      for (const idx of combo) v ^= earlier[idx];
      candidates.push(v);
      taken++;
      if (taken >= MAX_COMBINATIONS_PER_DEPENDENCY) break;
    }
  }
  earlier.push(dep);
  for (const v of candidates) {
    prof.deps_tried++;
    const [x, y] = squarePair(n, primes, relations, v);
    const d = split(n, x, y);
    if (d !== null) return d;
  }
  return null;
}

function attempt(n, bound, params, prof) {
  prof.beginAttempt(bound);
  const m = params.halfWidth;
  const length = 2 * m + 1;
  let qRef = isqrtB(n >> 1n) * BigInt(m);
  if (qRef < 1n) qRef = 1n;
  const log2QRef = bitLength(qRef) - 1;
  const scale = logScaleFor(log2QRef);

  let primes, roots, logs, primorial;
  let t0 = performance.now();
  try {
    [primes, roots] = buildFactorBase(n, bound);
    if (primes.length === 0) return null;
    logs = scaledLogs(primes, scale);
    primorial = 1n;
    for (const p of primes) primorial *= BigInt(p);
  } finally {
    prof.add("factor_base", t0);
  }
  const fbSize = primes.length + 1;
  prof.fb_size = fbSize;

  const slack = EXTRA_SLACK_BITS + SLACK_FACTOR * Math.log2(bound);
  const extraUnits = lpSlackUnits(bound, scale, params.lpMultiplier);
  const threshold = Math.ceil((log2QRef - slack) * scale) - extraUnits;

  const baseBudget = 2 ** 16 * (fbSize + 16);
  const maxBudget = baseBudget * params.maxSieveExtensions;
  const limit = lpBound(bound, params.lpMultiplier);
  const basis = new IncrementalBasis();
  const relations = [];
  const dependencies = [];
  const hubs = new Map();
  const seenLhs = new Set();

  const aTarget = isqrtB(2n * n) / BigInt(m);
  const [s, loIdx, hiIdx] = chooseS(primes, aTarget);

  if (s === 0) {
    const b = isqrtB(n);
    const c = b * b - n;
    const M = BigInt(m);
    const soln1 = primes.map((p, k) => (p > 2 ? Number(modB(BigInt(roots[k]) - b + M, BigInt(p))) : Number((1n - b + M) & 1n)));
    const soln2 = primes.map((p, k) => (p > 2 ? Number(modB(-BigInt(roots[k]) - b + M, BigInt(p))) : soln1[k]));
    t0 = performance.now();
    const hits = sievePoly(length, primes, logs, soln1, soln2, threshold, 0);
    prof.polys++;
    prof.add("sieve", t0);
    return processPolyHits(n, 1n, b, c, m, [], hits, primes, primorial, limit, hubs, seenLhs, relations, basis, dependencies, prof);
  }

  const startK = sieveStartIndex(primes, bound, s);
  const updStart = Math.max(1, startK);
  let candidatesSieved = 0;
  const numB = 1 << (s - 1);
  const np = primes.length;

  for (const aIndices of iterATuples(primes, aTarget, s, loIdx, hiIdx)) {
    if (candidatesSieved >= maxBudget) break;
    t0 = performance.now();
    const [a, b0, bList, soln1, soln2, bAinv] = initAPolynomial(m, primes, roots, aIndices);
    let b = b0;
    prof.add("sieve", t0);

    for (let polyIdx = 0; polyIdx < numB; polyIdx++) {
      if (candidatesSieved >= maxBudget) break;
      if (polyIdx > 0) {
        t0 = performance.now();
        const low = polyIdx & -polyIdx;
        const nu = 31 - Math.clz32(low) + 1;
        const deltaRow = bAinv[nu];
        if (((polyIdx >> nu) & 1) === 0) {
          b -= 2n * bList[nu];
          for (let k = updStart; k < np; k++) {
            let r1 = soln1[k];
            if (r1 < 0) continue;
            const p = primes[k];
            const d = deltaRow[k];
            r1 += d;
            if (r1 >= p) r1 -= p;
            soln1[k] = r1;
            let r2 = soln2[k] + d;
            if (r2 >= p) r2 -= p;
            soln2[k] = r2;
          }
        } else {
          b += 2n * bList[nu];
          for (let k = updStart; k < np; k++) {
            let r1 = soln1[k];
            if (r1 < 0) continue;
            const p = primes[k];
            const d = deltaRow[k];
            r1 -= d;
            if (r1 < 0) r1 += p;
            soln1[k] = r1;
            let r2 = soln2[k] - d;
            if (r2 < 0) r2 += p;
            soln2[k] = r2;
          }
        }
        prof.add("sieve", t0);
      }

      const c = (b * b - n) / a;
      t0 = performance.now();
      const hits = sievePoly(length, primes, logs, soln1, soln2, threshold, startK);
      prof.polys++;
      candidatesSieved += length;
      prof.add("sieve", t0);

      const d = processPolyHits(n, a, b, c, m, aIndices, hits, primes, primorial, limit, hubs, seenLhs, relations, basis, dependencies, prof);
      if (d !== null) return d;
    }
  }
  return null;
}

function sieveFactor(n, prof) {
  const params = sieveParams(n);
  let b = params.bound;
  for (let i = 0; i < MAX_BOUND_DOUBLINGS; i++) {
    let d;
    try {
      d = attempt(n, b, params, prof);
    } catch (e) {
      if (e instanceof FactorFound) return e.divisor;
      throw e;
    }
    if (d !== null && d !== undefined) return d;
    b *= 2;
  }
  throw new FactorizationFailed("no dependency produced a non-trivial factor of N=" + n);
}

function applyGuards(n) {
  if (isProbablePrime(n)) return [1n, n];
  if (n % 2n === 0n) return [2n, n / 2n];
  const small = smallestSmallFactor(n);
  if (small !== null) return [BigInt(small), n / BigInt(small)];
  const r = isqrtB(n);
  if (r * r === n) return [r, r];
  return null;
}

export function factor(n, prof) {
  if (n < 2n) throw new InvalidInput("N must be an integer >= 2, got " + n);
  let t0 = performance.now();
  const guarded = applyGuards(n);
  prof.add("guards", t0);
  if (guarded !== null) return guarded;
  const d = sieveFactor(n, prof);
  return [d, n / d];
}

// ---------------------------------------------------------------------------
// CLI (core/spec/cli.md)
// ---------------------------------------------------------------------------
function pyRepr(s) {
  // Python repr of an ASCII string, for matching error text style (not checked by verify).
  if (s.includes("'") && !s.includes('"')) return '"' + s + '"';
  return "'" + s.replace(/\\/g, "\\\\").replace(/'/g, "\\'") + "'";
}

function parseN(raw) {
  const text = raw.trim();
  if (!/^-?[0-9]+$/.test(text) || !/^[\x00-\x7f]*$/.test(text)) {
    throw new InvalidInput("not a decimal integer: " + pyRepr(text));
  }
  return BigInt(text);
}

export function solve(raw) {
  const prof = new Profile();
  const start = performance.now();
  let n = null;
  try {
    n = parseN(raw);
    const [p, q] = factor(n, prof);
    const elapsed = performance.now() - start;
    return [
      {
        n: n.toString(),
        status: p === 1n || q === 1n ? "prime" : "factored",
        p: p.toString(),
        q: q.toString(),
        elapsed_ms: Number(elapsed.toFixed(6)),
        stats: prof.toStats(),
      },
      0,
    ];
  } catch (e) {
    if (e instanceof InvalidInput) return [{ n: raw.trim(), status: "invalid", error: e.message }, 2];
    if (e instanceof FactorizationFailed) return [{ n: n.toString(), status: "failed", error: e.message }, 1];
    throw e;
  }
}

/** Runtime name + version actually executing this file, e.g. "node v24.24.0", "bun 1.4.5", "deno 2.9.9". */
function runtimeVersion() {
  if (typeof Deno !== "undefined" && Deno.version?.deno) return `deno ${Deno.version.deno}`;
  if (typeof Bun !== "undefined" && Bun.version) return `bun ${Bun.version}`;
  if (process.versions?.node) return `node ${process.version}`;
  return "unknown JavaScript runtime";
}

async function main() {
  const args = process.argv.slice(2);
  if (args.length === 1 && args[0] === "--version") {
    process.stdout.write(runtimeVersion() + "\n");
    return 0;
  }
  if (args.length === 1 && args[0] === "--batch") {
    const rl = createInterface({ input: process.stdin, crlfDelay: Infinity });
    for await (const line of rl) {
      if (!line.trim()) continue;
      const [payload] = solve(line);
      process.stdout.write(JSON.stringify(payload) + "\n");
    }
    return 0;
  }
  if (args.length > 1) {
    process.stderr.write("usage: <js-runtime> qsp.mjs [N | --batch | --version]   (reads N from stdin when omitted)\n");
    return 2;
  }
  const raw = args.length === 1 ? args[0] : readFileSync(0, "utf8");
  const [payload, code] = solve(raw);
  process.stdout.write(JSON.stringify(payload) + "\n");
  return code;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().then((code) => process.exit(code));
}
