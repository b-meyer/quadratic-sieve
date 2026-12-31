import { PARAM_TABLE_MIN_DIGITS } from '../chart.ts';
import type { DigitCounters } from './costModel.ts';
import { predictWork } from './costModel.ts';

/**
 * One representative point of a series: the digit count and its (median) value.
 */
export interface RefPoint {
  digits: number;
  med: number;
}

/**
 * Single continuous theoretical cost curve T(N) = c * W(N) derived from Spec v5's parameters, plus
 * the guard-path constant for d <= 4 when guard-only buckets exist.
 */
export interface Theory {
  /**
   * Single scale constant c (ms per unit work) fitted by OLS in log space over all sieve digits.
   */
  c: number;
  /**
   * Log-space R^2 of T(N) = c * W(N) over the fitted sieve digits.
   */
  r2: number;
  /**
   * Number of sieve-regime digits used to fit c.
   */
  n: number;
  /**
   * Single continuous curve across the domain (guard constant <= 4d -> c * W(N) for >= 5d).
   */
  curve: { digits: number; ms: number }[];
  hasGuard: boolean;
  guard: number;
}

/**
 * Digit counts from `lo` to `hi` in steps of one half.
 */
export function halfSteps(lo: number, hi: number): number[] {
  const out: number[] = [];
  for (let d = lo; d <= hi + 1e-9; d += 0.5) out.push(Math.round(d * 2) / 2);
  return out;
}

/**
 * Builds the continuous Spec v5 theoretical curve T(N) = c * W(N) over [lo, hi].
 *
 * One constant c is fitted by least squares in log space (geometric mean of med / W(d)) across
 * every point in `pts` where the sieve model applies (d >= 5 and W(d) > 0). The 50d parameter-table
 * jump emerges directly from W(N) — no separate segments, no per-regime constants, no setup floor.
 * Guard-only inputs (d <= 4) use the measured guard constant when present.
 */
export function buildTheory(
  pts: RefPoint[],
  lo: number,
  hi: number,
  counters?: ReadonlyMap<number, DigitCounters>,
  guard = NaN,
): Theory | null {
  const pairs: { digits: number; med: number; work: number }[] = [];
  for (const p of pts) {
    if (p.digits <= 4 || !(p.med > 0)) continue;
    const w = predictWork(p.digits, counters?.get(p.digits)).work;
    if (w > 0) pairs.push({ digits: p.digits, med: p.med, work: w });
  }
  if (pairs.length < 2) return null;

  const logC = pairs.reduce((sum, p) => sum + Math.log(p.med / p.work), 0) / pairs.length;
  const c = Math.exp(logC);
  if (!(c > 0)) return null;

  const meanY = pairs.reduce((sum, p) => sum + Math.log(p.med), 0) / pairs.length;
  let ssRes = 0;
  let ssTot = 0;
  for (const p of pairs) {
    const y = Math.log(p.med);
    const yHat = logC + Math.log(p.work);
    ssRes += (y - yHat) ** 2;
    ssTot += (y - meanY) ** 2;
  }
  const r2 = ssTot > 0 ? 1 - ssRes / ssTot : 1;

  const hasGuard = guard > 0 && lo <= 4 && hi >= 5;
  const curve: { digits: number; ms: number }[] = [];
  const dLo = Math.ceil(lo);
  const dHi = Math.floor(hi);
  if (hasGuard) {
    curve.push({ digits: lo, ms: guard });
    if (lo < 4) curve.push({ digits: 4, ms: guard });
  }
  const startD = hasGuard ? 5 : Math.max(5, dLo);
  for (let d = startD; d <= dHi; d++) {
    const w = predictWork(d, counters?.get(d)).work;
    if (w > 0) curve.push({ digits: d, ms: c * w });
  }
  if (curve.length < 2) return null;
  return { c, r2, n: pairs.length, curve, hasGuard, guard };
}

/**
 * One OLS fit ln(y) = b0 + alpha * sqrt(ln N * ln ln N), drawn only over the digit range it was
 * fitted on.
 */
export interface FitSegment {
  alpha: number;
  r2: number;
  n: number;
  from: number;
  to: number;
  curve: { digits: number; ms: number }[];
}

/**
 * X(d) = sqrt(ln N * ln ln N) for N = 10^d, the exponent of L_N[1/2, alpha].
 */
function lx(d: number): number {
  const lnN = d * Math.LN10;
  return Math.sqrt(lnN * Math.log(lnN));
}

/**
 * OLS of ln(med) on lx(digits) over `sel`; null with fewer than 2 points or no spread in x.
 */
export function olsFit(sel: RefPoint[]): FitSegment | null {
  if (sel.length < 2) return null;
  const xs = sel.map((p) => lx(p.digits)),
    ys = sel.map((p) => Math.log(p.med));
  const n = sel.length;
  const mx = xs.reduce((a, v) => a + v, 0) / n,
    my = ys.reduce((a, v) => a + v, 0) / n;
  let sxx = 0,
    sxy = 0,
    syy = 0;
  for (let i = 0; i < n; i++) {
    sxx += (xs[i] - mx) ** 2;
    sxy += (xs[i] - mx) * (ys[i] - my);
    syy += (ys[i] - my) ** 2;
  }
  if (!(sxx > 0)) return null;
  const alpha = sxy / sxx,
    b0 = my - alpha * mx;
  let sse = 0;
  for (let i = 0; i < n; i++) sse += (ys[i] - (b0 + alpha * xs[i])) ** 2;
  const from = sel[0].digits,
    to = sel[n - 1].digits;
  return {
    alpha,
    r2: syy > 0 ? 1 - sse / syy : 1,
    n,
    from,
    to,
    curve: halfSteps(from, to).map((d) => ({ digits: d, ms: Math.exp(b0 + alpha * lx(d)) })),
  };
}

/**
 * Empirical best fits of `pts` (sorted by digits): two separate OLS fits, 24-49d and
 * PARAM_TABLE_MIN_DIGITS-and-up, when both sides have >= 2 points; otherwise one fit over >= 24d
 * (falling back to >= 12d, then every point). Each curve covers only its own fitted range.
 */
export function bestFits(pts: RefPoint[]): FitSegment[] {
  const lowSel = pts.filter((p) => p.digits >= 24 && p.digits < PARAM_TABLE_MIN_DIGITS);
  const highSel = pts.filter((p) => p.digits >= PARAM_TABLE_MIN_DIGITS);
  if (lowSel.length >= 2 && highSel.length >= 2) {
    const a = olsFit(lowSel),
      b = olsFit(highSel);
    if (a && b) return [a, b];
  }
  let sel = pts.filter((p) => p.digits >= 24);
  if (sel.length < 3) sel = pts.filter((p) => p.digits >= 12);
  if (sel.length < 3) sel = pts;
  const one = olsFit(sel);
  return one ? [one] : [];
}
