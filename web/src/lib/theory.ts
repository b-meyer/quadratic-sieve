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
  curve: { digits: number; ms: number }[];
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
 * Anchors c on the sieve-dominated tail of `pts`: points >= 28d when at least 2 exist and the data
 * reaches 28d, otherwise the top 3 buckets.
 */
function anchorC(pts: RefPoint[]): { c: number; tailLabel: string } {
  const maxD = pts[pts.length - 1].digits;
  let tail = pts.filter((p) => p.digits >= 28);
  let tailLabel = 'tail ≥28d';
  if (maxD < 28 || tail.length < 2) {
    tail = pts.slice(-3);
    tailLabel = 'top ' + tail.length + ' buckets';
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
 *   below it (v3 formula) and from it up (parameter table), with one more step there. A domain
 *   starting at or above the break is never split: it is the table-side branch alone, drawn from
 *   `lo` with a single anchor, so no segment or step appears at its left edge. c is anchored on the
 *   sieve-dominated tail. Pass `floor` 0 and `guard` NaN when the series has no overhead floors.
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
  const lowAnchor = anchorC(split ? below : pts);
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
  let curve: { digits: number; ms: number }[];
  if (hasGuard) {
    curve = [{ digits: lo, ms: guard }];
    if (lo < 4) curve.push({ digits: 4, ms: guard });
    curve.push({ digits: 5, ms: upper(5) });
  } else {
    curve = [];
  }
  curve.push(...halfSteps(from, upTo).map((d) => ({ digits: d, ms: upper(d) })));
  if (split) {
    curve.push(...halfSteps(PARAM_TABLE_MIN_DIGITS, hi).map((d) => ({ digits: d, ms: upper(d) })));
  }
  // Knee: where c * L_N crosses the floor (bisection), searched from 5d when guard buckets exist.
  const klo = hasGuard ? Math.max(lo, 5) : lo;
  const knee =
    findKnee(c, floor, klo, split ? PARAM_TABLE_MIN_DIGITS - 1 : hi) ??
    (split ? findKnee(cHi, floor, PARAM_TABLE_MIN_DIGITS, hi) : null);
  return { c, tailLabel, knee, curve, hasGuard, guard, floor, split };
}
