// Spec v5 theoretical cost model T(N) = c * W(N).
//
// Derives predicted work W(N) directly from Spec v5's own parameters and algorithm
// (core/spec/algorithm.md, langs/python/qsp/sieve.py, langs/python/qsp/gf2.py):
// - Stage 1 parameter selection: below 50d uses Spec v3's asymptotic B formula and bit-length M
//   step function (lp_multiplier = 30); at 50d+ uses Spec v4's 16-row digit-keyed table with exact
//   integer linear interpolation on B and step functions on M and lp_multiplier.
// - Stage 3 SIQS + 1LP yield: Dickman rho(u) integrated over the polynomial value profile
//   |Q(t)| = M * sqrt(N/2) * |2*t^2 - 1| for t in [0, 1] (Crandall & Pomerance §6.1; Contini 1997
//   §2.3; Silverman 1987), plus single-large-prime semi-smoothness integral
//   integral_1^v rho(u - w) / w dw and Poisson hub/star collision estimate over w = ln(q)/ln(B),
//   filtered by Spec v5's fixed byte-sieve threshold T = log2(q_ref) - (4 + 1.1 * log2(B)) and
//   small-prime skipping (p <= 29 when s > 0 and B >= 500).
// - Unit-weight operation count (no per-term fitted weights):
//     W(N) = polys * ((2*M + 1) * (S_sieve + 1) + fb_size) + fb_size^3 / 768
//   where S_sieve = sum_{p <= B, not skipped} (1/2 for p=2, 1/p for odd p) is the expected
//   log-additions per sieve position (Legendre density 1/2 * 2 roots/p = 1/p), +1 accounts for
//   array zero/scan, fb_size is per-polynomial Contini Gray-code root updates, and fb_size^3 / 768
//   is the triangular 64-bit bit-packed GF(2) word-op integral integral_0^F (1/2)(F-p)(p/64) dp.

import { PARAM_TABLE_MIN_DIGITS } from '../chart.ts';
import type { SweepDoc } from '../metrics';

/**
 * Spec v4/v5 16-row parameter table (core/spec/algorithm.md §3.1, langs/python/qsp/sieve.py):
 * [digits, B, M, lp_multiplier, rel_surplus]. Active lookup uses d >= TABLE_MIN_DIGITS (50).
 */
const PARAM_TABLE: readonly [number, number, number, number, number][] = [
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

const EXTRA_SLACK_BITS = 4.0;
const SLACK_FACTOR = 1.1;
const SIEVE_SKIP_MAX = 29;
const SIEVE_SKIP_MIN_BOUND = 500;
const A_MIN_PAIR = 31 * 37;

export interface SpecParams {
  B: number;
  M: number;
  lpMultiplier: number;
  relSurplus: number;
}

export interface DigitCounters {
  B?: number | null;
  fbSize?: number | null;
}

export interface WorkPrediction {
  digits: number;
  guardOnly: boolean;
  B: number;
  M: number;
  fbSize: number;
  lpBound: number;
  skipSmall: boolean;
  polys: number;
  relations: number;
  partials: number;
  combined: number;
  sSieve: number;
  wSieve: number;
  wLa: number;
  work: number;
}

// --- Dickman rho(u) via RK4 on the delay-differential equation u * rho'(u) = -rho(u - 1) --------

const RHO_H = 0.002;
const RHO_U_MAX = 12;
let rhoTable: Float64Array | null = null;

function ensureRhoTable(): Float64Array {
  if (rhoTable) return rhoTable;
  const steps = Math.round(RHO_U_MAX / RHO_H);
  const t = new Float64Array(steps + 1);
  for (let i = 0; i <= steps; i++) {
    const u = i * RHO_H;
    if (u <= 1) t[i] = 1;
    else if (u <= 2) t[i] = 1 - Math.log(u);
  }
  const interp = (u: number): number => {
    if (u <= 1) return 1;
    if (u <= 2) return 1 - Math.log(u);
    if (u >= RHO_U_MAX) return 0;
    const x = u / RHO_H;
    const i = Math.floor(x);
    return t[i] + (x - i) * (t[i + 1] - t[i]);
  };
  for (let i = Math.round(2 / RHO_H); i < steps; i++) {
    const u = i * RHO_H;
    const k1 = -interp(u - 1) / u;
    const k2 = -interp(u + 0.5 * RHO_H - 1) / (u + 0.5 * RHO_H);
    const k4 = -interp(u + RHO_H - 1) / (u + RHO_H);
    t[i + 1] = Math.max(0, t[i] + (RHO_H / 6) * (k1 + 4 * k2 + k4));
  }
  rhoTable = t;
  return t;
}

/**
 * Dickman's rho(u): asymptotic probability that a random integer N has no prime factor > N^(1/u).
 * Exact on [0, 2]; RK4-integrated on (2, 12] to >= 7 decimal digits of accuracy.
 */
export function dickmanRho(u: number): number {
  if (u <= 1) return 1;
  if (u <= 2) return 1 - Math.log(u);
  if (u >= RHO_U_MAX) return 0;
  const t = ensureRhoTable();
  const x = u / RHO_H;
  const i = Math.floor(x);
  return t[i] + (x - i) * (t[i + 1] - t[i]);
}

// --- Prime table (lazy sieve up to 300,000 for exact Mertens sum S_sieve and pi(B)) -------------

const PRIME_CAP = 300_000;
let primesCache: number[] | null = null;
let smallPrimesCache: number[] | null = null;

function primes(): number[] {
  if (primesCache) return primesCache;
  const comp = new Uint8Array(PRIME_CAP + 1);
  const out: number[] = [];
  for (let i = 2; i <= PRIME_CAP; i++) {
    if (!comp[i]) {
      out.push(i);
      if (i * i <= PRIME_CAP) {
        for (let j = i * i; j <= PRIME_CAP; j += i) comp[j] = 1;
      }
    }
  }
  primesCache = out;
  smallPrimesCache = out.filter((p) => p <= SIEVE_SKIP_MAX);
  return out;
}

function smallPrimes(): number[] {
  if (!smallPrimesCache) primes();
  return smallPrimesCache!;
}

/**
 * Expected sieve log-additions per position across non-skipped FB primes: p = 2 contributes 1/2 (1
 * root); each odd p <= B has Legendre density 1/2 and 2 roots -> 1/p. For B beyond PRIME_CAP, adds
 * Mertens' asymptotic tail ln(ln(B)) - ln(ln(PRIME_CAP)).
 */
export function sieveOpsPerPos(B: number, skipSmall: boolean): number {
  const ps = primes();
  let sum = 0;
  for (let i = 0; i < ps.length; i++) {
    const p = ps[i];
    if (p > B) break;
    if (skipSmall && p <= SIEVE_SKIP_MAX) continue;
    sum += p === 2 ? 0.5 : 1 / p;
  }
  if (B > PRIME_CAP) sum += Math.log(Math.log(B)) - Math.log(Math.log(PRIME_CAP));
  return sum;
}

/**
 * Expected factor-base size |FB| = 1 (sign row) + 1 (p=2) + 0.5 * (pi(B) - 1). Exact |FB| depends
 * on N's quadratic residues, so recorded fb_size should be passed when known.
 */
export function estimateFbSize(B: number): number {
  if (B <= PRIME_CAP) {
    const ps = primes();
    let odd = 0;
    for (let i = 1; i < ps.length && ps[i] <= B; i++) odd++;
    return Math.round(2 + 0.5 * odd);
  }
  const lnB = Math.log(B);
  const piEst = B / (lnB - 1);
  return Math.round(2 + 0.5 * (piEst - 1));
}

/**
 * Spec v5 Stage 1 parameters for a decimal digit count d (and optional ln(N), defaulting to
 * ln(10^(d - 0.5))). Matches core/spec/algorithm.md §3.1 and langs/python/qsp/sieve.py exactly.
 */
export function specParams(digits: number, lnN = Math.LN10 * (digits - 0.5)): SpecParams {
  if (digits < PARAM_TABLE_MIN_DIGITS) {
    const B = Math.max(30, Math.ceil(Math.exp(0.5 * Math.sqrt(lnN * Math.log(lnN)))));
    const bits = Math.floor(lnN / Math.LN2) + 1;
    const M =
      bits <= 40
        ? 2048
        : bits <= 64
          ? 4096
          : bits <= 96
            ? 8192
            : bits <= 120
              ? 16384
              : bits <= 145
                ? 32768
                : 65536;
    return { B, M, lpMultiplier: 30, relSurplus: 32 };
  }
  const last = PARAM_TABLE[PARAM_TABLE.length - 1];
  if (digits >= last[0]) {
    let B = last[1];
    for (let i = 0; i < digits - last[0]; i++) B = Math.floor((B * 115) / 100);
    return { B, M: last[2], lpMultiplier: last[3], relSurplus: last[4] };
  }
  for (let i = 0; i < PARAM_TABLE.length - 1; i++) {
    const [d0, b0, m0, lp0, rs0] = PARAM_TABLE[i];
    const [d1, b1] = PARAM_TABLE[i + 1];
    if (digits >= d0 && digits < d1) {
      const B = b0 + Math.floor(((b1 - b0) * (digits - d0)) / (d1 - d0));
      return { B, M: m0, lpMultiplier: lp0, relSurplus: rs0 };
    }
  }
  return { B: last[1], M: last[2], lpMultiplier: last[3], relSurplus: last[4] };
}

/**
 * Expected missing log2 bits in the uint8 sieve accumulator for a B-smooth value of smoothness
 * index u: primes p <= 29 when skipped (s > 0, B >= 500) plus prime powers p^k (k >= 2),
 * conditioned on smoothness via Dickman's theorem P(p^k | Q | smooth) ~ r_p * rho(u - k*ln p/ln
 * B)/rho(u).
 */
function condMissBits(u: number, lnB: number, skipSmall: boolean): number {
  const ru = dickmanRho(u);
  if (!(ru > 0)) return 4.5;
  const sp = smallPrimes();
  let bits = 0;
  for (let i = 0; i < sp.length; i++) {
    const p = sp[i];
    const lp = Math.log(p);
    const l2p = lp / Math.LN2;
    const baseRate = p === 2 ? 0.5 : 1 / p;
    const kStart = skipSmall ? 1 : 2;
    let pk = p ** (kStart - 1);
    for (let k = kStart; k <= 10; k++) {
      const uRem = u - (k * lp) / lnB;
      if (uRem < 0) break;
      bits += Math.min(1, (baseRate / pk) * (dickmanRho(uRem) / ru)) * l2p;
      pk *= p;
    }
  }
  return bits + 0.1; // prime powers p^k (k >= 2) for p > 29
}

const predCache = new Map<string, WorkPrediction>();

/**
 * Predicts Spec v5 polynomials, relations/partials/combined, and total unit work W(N) for a given
 * decimal digit count. Uses recorded B / fb_size when provided (fb_size depends on N's quadratic
 * residues; B below 50d can double on tiny N), falling back to specParams / estimateFbSize.
 */
export function predictWork(
  digits: number,
  opts?: DigitCounters & { lnN?: number },
): WorkPrediction {
  const lnN = opts?.lnN ?? Math.LN10 * (digits - 0.5);
  const bOv = opts?.B != null && opts.B > 0 ? opts.B : null;
  const fbOv = opts?.fbSize != null && opts.fbSize > 0 ? opts.fbSize : null;
  const cacheKey = opts?.lnN == null ? `${digits}:${bOv ?? ''}:${fbOv ?? ''}` : '';
  if (cacheKey) {
    const hit = predCache.get(cacheKey);
    if (hit) return hit;
  }

  if (digits <= 4 || opts?.B === 0 || opts?.fbSize === 0) {
    const out: WorkPrediction = {
      digits,
      guardOnly: true,
      B: 0,
      M: 0,
      fbSize: 0,
      lpBound: 0,
      skipSmall: false,
      polys: 0,
      relations: 0,
      partials: 0,
      combined: 0,
      sSieve: 0,
      wSieve: 0,
      wLa: 0,
      work: 0,
    };
    if (cacheKey) predCache.set(cacheKey, out);
    return out;
  }

  const sp = specParams(digits, lnN);
  const B = bOv ?? sp.B;
  const M = sp.M;
  const fbSize = fbOv ?? estimateFbSize(B);
  const lpBound = Math.min(B * B, sp.lpMultiplier * B);
  const lnB = Math.log(B);
  const log2B = Math.log2(B);
  const v = Math.log(lpBound) / lnB;
  const lnQmax = Math.log(M) + 0.5 * (lnN - Math.LN2);
  const lnAtarget = 0.5 * (lnN + Math.LN2) - Math.log(M);
  const isSiqs = fbSize >= 4 && lnAtarget >= Math.log(A_MIN_PAIR);
  const skipSmall = isSiqs && B >= SIEVE_SKIP_MIN_BOUND;
  const slack = EXTRA_SLACK_BITS + SLACK_FACTOR * log2B;

  // Quadrature over t = |x|/M in [0, 1] and w = ln(q)/ln(B) in [1, v].
  const QT = 32;
  const QW = 16;
  const dw = (v - 1) / QW;
  let pFull = 0;
  let pPart = 0;
  const pPartW = new Float64Array(QW);

  for (let i = 0; i < QT; i++) {
    const t = (i + 0.5) / QT;
    const shape = isSiqs ? Math.abs(2 * t * t - 1) : 2 * t;
    const clampedShape = Math.max(shape, 1e-6);
    const log2Shape = Math.log2(clampedShape);
    const lnVal = isSiqs
      ? lnQmax + Math.log(clampedShape)
      : Math.log(M) + 0.5 * lnN + Math.log(clampedShape);
    const u = Math.max(0, lnVal / lnB);

    const mbFull = condMissBits(u, lnB, skipSmall);
    const marginFull = slack + log2Shape;
    const passFull = marginFull <= 0 ? 0 : mbFull <= 0.1 ? 1 : 1 - Math.exp(-marginFull / mbFull);
    pFull += (dickmanRho(u) * passFull) / QT;

    for (let j = 0; j < QW; j++) {
      const w = 1 + (j + 0.5) * dw;
      const uRem = Math.max(0, u - w);
      const mbPart = condMissBits(uRem, lnB, skipSmall);
      const marginPart = slack + log2Shape - w * log2B;
      const passPart = marginPart <= 0 ? 0 : mbPart <= 0.1 ? 1 : 1 - Math.exp(-marginPart / mbPart);
      const contrib = ((dickmanRho(uRem) / w) * passPart * dw) / QT;
      pPart += contrib;
      pPartW[j] += contrib;
    }
  }

  const L = 2 * M + 1;
  const fullPerPoly = L * pFull;
  const partPerPoly = L * pPart;

  // Poisson hub/star collision integral over valid LP primes (Legendre density 1/2).
  const dn = new Float64Array(QW);
  for (let j = 0; j < QW; j++) {
    const w0 = 1 + j * dw;
    const w1 = w0 + dw;
    const wm = 0.5 * (w0 + w1);
    dn[j] = (0.5 * (Math.exp(w1 * lnB) - Math.exp(w0 * lnB))) / (wm * lnB);
  }
  const combinedAt = (k: number): number => {
    let c = 0;
    for (let j = 0; j < QW; j++) {
      const tot = k * L * pPartW[j];
      const n = dn[j];
      if (!(n > 0) || !(tot > 0)) continue;
      const lam = tot / n;
      c += n * (lam < 1e-4 ? 0.5 * lam * lam * (1 - lam / 3) : lam - 1 + Math.exp(-lam));
    }
    return c;
  };

  // Online GF(2) exits on the first splitting dependency, near fb_size relations.
  const target = fbSize;
  let lo = 0;
  let hi = 1;
  while (hi * fullPerPoly + combinedAt(hi) < target && hi < 1e9) hi *= 2;
  for (let iter = 0; iter < 50; iter++) {
    const mid = 0.5 * (lo + hi);
    if (mid * fullPerPoly + combinedAt(mid) < target) lo = mid;
    else hi = mid;
  }
  const polys = Math.max(1, 0.5 * (lo + hi));
  const partials = polys * partPerPoly;
  const combined = combinedAt(polys);
  const relations = polys * fullPerPoly + combined;

  const sSieve = sieveOpsPerPos(B, skipSmall);
  const wSieve = polys * (L * (sSieve + 1) + fbSize);
  // Triangular 64-bit word ops for bit-packed GF(2): integral_0^F (1/2)(F-p)(p/64) dp = F^3 / 768.
  const wLa = (fbSize * fbSize * fbSize) / 768;
  const out: WorkPrediction = {
    digits,
    guardOnly: false,
    B,
    M,
    fbSize,
    lpBound,
    skipSmall,
    polys,
    relations,
    partials,
    combined,
    sSieve,
    wSieve,
    wLa,
    work: wSieve + wLa,
  };
  if (cacheKey) predCache.set(cacheKey, out);
  return out;
}

/**
 * Extracts per-digit recorded median { B, fbSize } from a SweepDoc (using work_summary when
 * present, otherwise computing from the first language with counters).
 */
export function sweepCounterMap(sweep: SweepDoc | null | undefined): Map<number, DigitCounters> {
  const out = new Map<number, DigitCounters>();
  if (!sweep) return out;
  if (sweep.work_summary?.digits?.length) {
    for (const row of sweep.work_summary.digits) {
      out.set(row.digits, { B: row.B, fbSize: row.fb_size });
    }
    return out;
  }
  for (const l of Object.values(sweep.languages)) {
    const byD = new Map<number, { B: number[]; fb: number[] }>();
    for (const v of l.vectors) {
      if (v.status !== 'ok' || !v.counters) continue;
      let e = byD.get(v.digits);
      if (!e) {
        e = { B: [], fb: [] };
        byD.set(v.digits, e);
      }
      e.B.push(v.counters.B);
      e.fb.push(v.counters.fb_size);
    }
    if (!byD.size) continue;
    const med = (xs: number[]) => {
      const a = [...xs].sort((x, y) => x - y);
      return a[a.length >> 1];
    };
    for (const [d, e] of byD) out.set(d, { B: med(e.B), fbSize: med(e.fb) });
    break;
  }
  return out;
}
