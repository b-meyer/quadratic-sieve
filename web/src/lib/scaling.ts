// Formula-only scaling functions B(N), M(N) from core/spec/algorithm.md stage 1.
// Nothing here factors anything: it only evaluates the closed-form bound for a given input size.

export const SPEC_ALPHA = Math.SQRT2 / 4;
export const SPEC_SCALE = 1.25;

export interface ScalingKnobs {
  formula: "spec" | "asymptotic";
  alpha: number;
  scale: number;
  /** M = ⌈k · |FB|⌉ + 1 (k = 1 is the spec's M = B + 1) */
  margin: number;
  qr: boolean;
}

export const specKnobs = (): ScalingKnobs => ({ formula: "spec", alpha: SPEC_ALPHA, scale: SPEC_SCALE, margin: 1, qr: false });

/** ln N for N ≈ 10^(digits − 1) · 3.16 (mid-decade), i.e. a typical d-digit number. */
export function lnNFromDigits(digits: number): number {
  return (digits - 0.5) * Math.LN10;
}

/** L(N) = e^√(ln N · ln ln N) */
export function lnL(lnN: number): number {
  return Math.sqrt(lnN * Math.log(lnN));
}

export interface Scaled {
  lnN: number;
  lnlnN: number;
  L: number;
  /** B (number of primes in the v1 factor base) */
  B: number;
  /** expected factor-base columns after the optional QR filter */
  fb: number;
  M: number;
  alpha: number;
  scale: number;
}

export function scaleFromLn(lnN: number, k: ScalingKnobs): Scaled {
  const alpha = k.formula === "spec" ? SPEC_ALPHA : k.alpha;
  const scale = k.formula === "spec" ? SPEC_SCALE : k.scale;
  const margin = k.formula === "spec" ? 1 : k.margin;
  const l = lnL(lnN);
  const B = Math.max(1, Math.trunc(scale * Math.exp(l * alpha)));
  // about half of the odd primes have (N/p) = 1; 2 is always kept
  const fb = k.qr ? Math.max(1, 1 + Math.ceil((B - 1) / 2)) : B;
  const M = Math.ceil(margin * fb) + 1;
  return { lnN, lnlnN: Math.log(lnN), L: Math.exp(l), B, fb, M, alpha, scale };
}

export const scaleFromDigits = (digits: number, k: ScalingKnobs): Scaled => scaleFromLn(lnNFromDigits(digits), k);

/** exact ln N from a decimal string (works for any length) */
export function lnOfDecimal(n: string): number {
  const head = n.slice(0, 15);
  return Math.log(Number(head)) + (n.length - head.length) * Math.LN10;
}
