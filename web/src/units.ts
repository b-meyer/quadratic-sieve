// Global time unit for the Metrics page (ms / s), persisted in localStorage.
import { ref } from 'vue';

export type TimeUnit = 'ms' | 's';
const KEY = 'qsp.timeUnit';
function initial(): TimeUnit {
  if (typeof window === 'undefined') return 'ms'; // prerender: no storage
  try {
    return localStorage.getItem(KEY) === 's' ? 's' : 'ms';
  } catch {
    return 'ms';
  }
}
export const timeUnit = ref<TimeUnit>(initial());
/**
 * Fixed decimals that keep `sig` significant digits for |v| < 1, without exponent notation.
 */
function smallFixed(v: number, sig: number): string {
  if (v === 0) return '0';
  const mag = Math.floor(Math.log10(Math.abs(v)));
  return v.toFixed(Math.min(12, Math.max(0, sig - 1 - mag)));
}

/**
 * Seconds with clean precision: 0.00015 s · 0.0002 s · 0.15 s · 1.78 s · 14.0 s · 120 s.
 */
export function fmtSeconds(ms: number): string {
  const s = ms / 1000;
  const a = Math.abs(s);
  if (a >= 100) return s.toFixed(0) + ' s';
  if (a >= 10) return s.toFixed(1) + ' s';
  if (a >= 1) return s.toFixed(2) + ' s';
  return smallFixed(s, 2) + ' s';
}

/**
 * Milliseconds: 0.152 ms · 3.4 ms · 152 ms · 14,021 ms.
 */
export function fmtMilliseconds(ms: number): string {
  const a = Math.abs(ms);
  if (a >= 1000) return Math.round(ms).toLocaleString('en-US') + ' ms';
  if (a >= 100) return ms.toFixed(0) + ' ms';
  if (a >= 1) return ms.toFixed(1) + ' ms';
  return ms.toFixed(3) + ' ms';
}

/**
 * A duration given in ms, in the selected unit (reactive: reads timeUnit).
 */
export function fmtTime(ms: number | null | undefined): string {
  if (ms == null || !Number.isFinite(ms)) return '—';
  return timeUnit.value === 's' ? fmtSeconds(ms) : fmtMilliseconds(ms);
}

/**
 * Axis tick label (no unit suffix; the axis title carries the unit) for a value given in ms.
 */
export function fmtTimeTick(ms: number): string {
  if (ms === 0) return '0';
  if (timeUnit.value === 'ms') {
    const a = Math.abs(ms);
    if (a >= 1000) return (ms / 1000).toLocaleString('en-US', { maximumFractionDigits: 1 }) + 'k';
    if (a >= 1) return ms.toLocaleString('en-US', { maximumFractionDigits: 1 });
    return smallFixed(ms, 1);
  }
  const s = ms / 1000;
  if (Math.abs(s) >= 1) return s.toLocaleString('en-US', { maximumFractionDigits: 1 });
  return smallFixed(s, 1);
}

/**
 * Auto-scaled duration for the redesigned Metrics visuals: 0.42 ms · 13.8 ms · 146.4 ms · 1.40 s ·
 * 9.04 s · 124 s.
 */
export function fmtAuto(ms: number | null | undefined): string {
  if (ms == null || !Number.isFinite(ms)) return '—';
  const a = Math.abs(ms);
  if (a >= 1000) {
    const s = ms / 1000;
    if (Math.abs(s) >= 100) return s.toFixed(0) + ' s';
    if (Math.abs(s) >= 10) return s.toFixed(1) + ' s';
    return s.toFixed(2) + ' s';
  }
  if (a >= 10) return ms.toFixed(1) + ' ms';
  if (a >= 1) return ms.toFixed(2) + ' ms';
  if (a === 0) return '0 ms';
  return smallFixed(ms, 2) + ' ms';
}

/**
 * A utilisation fraction (1.0 = one fully busy core) as a percentage: 33% · 101% · 398%.
 */
export function fmtPct(frac: number | null | undefined): string {
  if (frac == null || !Number.isFinite(frac)) return '—';
  const p = frac * 100;
  return (p >= 10 ? p.toFixed(0) : p.toFixed(1)) + '%';
}

/**
 * A 95% confidence interval as "low–high" in auto-scaled durations (negative lows clamp to 0).
 */
export function fmtCi(low: number | null | undefined, high: number | null | undefined): string {
  if (low == null || high == null) return '—';
  return fmtAuto(Math.max(0, low)) + '–' + fmtAuto(high);
}
