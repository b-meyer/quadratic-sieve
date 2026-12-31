import { PARAM_TABLE_MIN_DIGITS } from '../chart';
import { geomean, lnShape } from '../sweepData';

/**
 * One representative point of a series: the digit count and its (median) value.
 */
export interface RefPoint {
  digits: number;
  med: number;
}

/**
 * The piecewise theoretical scaling curve and the facts the Home legend reports about it.
 */
export interface Theory {
  c: number;
  tailLabel: string;
  knee: number | null;
  /**
   * Separate polylines: the curve is never drawn across the parameter-table break.
   */
  segments: { digits: number; ms: number }[][];
  hasGuard: boolean;
  guard: number;
  floor: number;
  split: boolean;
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
 * Anchors c on the sieve-dominated tail of `pts`.
 *
 * Calibration rule: points >= 28d when at least 2 exist and the data reaches 28d, otherwise the top
 * 3 buckets. For the segment that ends at the 50d break (`nearBreak`), only the 5 highest of
 * those.
 *
 * > = 28d points are used (the buckets nearest the break), so c * L_N follows the data right up to
 * > 49d and the 49d -> 50d step goes up like the measured time; anchoring on all of 28-49d dragged
 * > the 49d value ~24% above the 50d one.
 */
function anchorC(pts: RefPoint[], nearBreak = false): { c: number; tailLabel: string } {
  const maxD = pts[pts.length - 1].digits;
  let tail = pts.filter((p) => p.digits >= 28);
  let tailLabel = 'tail ≥28d';
  if (maxD < 28 || tail.length < 2) {
    tail = pts.slice(-3);
    tailLabel = 'top ' + tail.length + ' buckets';
  } else if (nearBreak && tail.length > 5) {
    tail = tail.slice(-5);
    tailLabel = 'top 5 buckets before ' + PARAM_TABLE_MIN_DIGITS + 'd';
  }
  return { c: geomean(tail.map((p) => p.med / lnShape(p.digits))), tailLabel };
}

/**
 * Bisects for the digit count in (a, b) where c * L_N crosses `floor`, or null when it doesn't.
 */
function findKnee(c: number, floor: number, a: number, b: number): number | null {
  if (!(a < b && c * lnShape(a) < floor && c * lnShape(b) > floor)) return null;
  for (let i = 0; i < 60; i++) {
    const m = (a + b) / 2;
    if (c * lnShape(m) < floor) a = m;
    else b = m;
  }
  return (a + b) / 2;
}

/**
 * Piecewise theory over the digit domain [lo, hi]:
 *
 * - With guard buckets (d <= 4): flat guard floor -> step up at 5d -> max(floor, c * L_N[1/2, 1]);
 * - Otherwise: max(floor, c * L_N[1/2, 1]);
 * - When the domain spans PARAM_TABLE_MIN_DIGITS (>= 2 points on each side), c is anchored separately
 *   below it (v3 formula) and from it up (parameter table); the two branches are returned as
 *   separate segments, never joined across the break. A domain starting at or above the break is
 *   never split: it is the table-side branch alone, drawn from `lo` with a single anchor, so no
 *   segment or step appears at its left edge. c is anchored on the sieve-dominated tail. Pass
 *   `floor` 0 and `guard` NaN when the series has no overhead floors.
 */
export function buildTheory(
  pts: RefPoint[],
  floor: number,
  guard: number,
  lo: number,
  hi: number,
): Theory | null {
  if (pts.length < 2 || !(floor >= 0)) return null;
  const below = pts.filter((p) => p.digits < PARAM_TABLE_MIN_DIGITS);
  const above = pts.filter((p) => p.digits >= PARAM_TABLE_MIN_DIGITS);
  const split =
    below.length >= 2 &&
    above.length >= 2 &&
    lo < PARAM_TABLE_MIN_DIGITS &&
    hi >= PARAM_TABLE_MIN_DIGITS;
  const lowAnchor = anchorC(split ? below : pts, split);
  const c = lowAnchor.c;
  const tailLabel = lowAnchor.tailLabel;
  if (!(c > 0)) return null;
  const cHi = split ? anchorC(above).c : c;
  if (!(cHi > 0)) return null;
  const hasGuard = guard > 0 && lo <= 4 && hi >= 5;
  const cAt = (d: number) => (split && d >= PARAM_TABLE_MIN_DIGITS ? cHi : c);
  const upper = (d: number) => Math.max(floor, cAt(d) * lnShape(d));
  const from = hasGuard ? 5.5 : lo;
  const upTo = split ? PARAM_TABLE_MIN_DIGITS - 1 : hi;
  const first: { digits: number; ms: number }[] = [];
  if (hasGuard) {
    first.push({ digits: lo, ms: guard });
    if (lo < 4) first.push({ digits: 4, ms: guard });
    first.push({ digits: 5, ms: upper(5) });
  }
  first.push(...halfSteps(from, upTo).map((d) => ({ digits: d, ms: upper(d) })));
  const segments = [first];
  if (split) {
    segments.push(halfSteps(PARAM_TABLE_MIN_DIGITS, hi).map((d) => ({ digits: d, ms: upper(d) })));
  }
  // Knee: where c * L_N crosses the floor (bisection), searched from 5d when guard buckets exist.
  const klo = hasGuard ? Math.max(lo, 5) : lo;
  const knee =
    findKnee(c, floor, klo, split ? PARAM_TABLE_MIN_DIGITS - 1 : hi) ??
    (split ? findKnee(cHi, floor, PARAM_TABLE_MIN_DIGITS, hi) : null);
  return { c, tailLabel, knee, segments, hasGuard, guard, floor, split };
}

/**
 * One OLS fit ln(ms) = b0 + alpha * sqrt(ln N * ln ln N), drawn only over the digit range it was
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
