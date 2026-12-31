import { PARAM_TABLE_MIN_DIGITS } from '../chart';
import { STAGES } from '../metrics';
import type { Stage } from '../metrics';
import type { Sample } from '../sweepData';
import { median } from '../sweepData';

/**
 * Split points into polylines: a gap is opened wherever `ok` fails and (optionally) across the
 * parameter-table break, so 49d is never joined to 50d.
 */
export function splitSegments<T extends { digits: number }>(
  pts: T[],
  ok: (p: T) => boolean = () => true,
  breakAt: number | null = PARAM_TABLE_MIN_DIGITS,
): T[][] {
  const out: T[][] = [];
  let cur: T[] = [];
  let prev: T | null = null;
  for (const p of pts) {
    if (!ok(p)) {
      if (cur.length) out.push(cur);
      cur = [];
      prev = null;
      continue;
    }
    if (prev && breakAt != null && prev.digits < breakAt && p.digits >= breakAt) {
      out.push(cur);
      cur = [];
    }
    cur.push(p);
    prev = p;
  }
  if (cur.length) out.push(cur);
  return out;
}

/**
 * The five spec stages plus the time inside a run that no stage accounts for.
 */
export type StageKey = Stage | 'unattributed';
export const STAGE_KEYS: StageKey[] = [...STAGES, 'unattributed'];
export const STAGE_KEY_LABELS: Record<StageKey, string> = {
  guards: 'Guards',
  factor_base: 'Factor Base',
  sieve: 'Sieve',
  gf2: 'GF(2)',
  extract: 'Extract',
  unattributed: 'Unattributed',
};
export const STAGE_KEY_COLOR: Record<StageKey, string> = {
  guards: 'var(--color-c6)',
  factor_base: 'var(--color-c3)',
  sieve: 'var(--color-c4)',
  gf2: 'var(--color-c5)',
  extract: 'var(--color-c2)',
  unattributed: 'var(--color-faint)',
};

/**
 * Per-stage ms of one sample, with `unattributed = max(0, inner - Σ stages)`.
 */
export function stageSplit(s: Sample): Record<StageKey, number> | null {
  if (!s.stage) return null;
  const out = { unattributed: 0 } as Record<StageKey, number>;
  let sum = 0;
  for (const st of STAGES) {
    out[st] = s.stage[st] ?? 0;
    sum += out[st];
  }
  out.unattributed = Math.max(0, s.inner - sum);
  return out;
}

/**
 * Median of each stage (and unattributed) over the samples at each digit count.
 */
export function stageMediansByDigit(samples: Sample[]): Map<number, Record<StageKey, number>> {
  const by = new Map<number, Record<StageKey, number>[]>();
  for (const s of samples) {
    const sp = stageSplit(s);
    if (sp) (by.get(s.digits) ?? by.set(s.digits, []).get(s.digits)!).push(sp);
  }
  const out = new Map<number, Record<StageKey, number>>();
  for (const [d, g] of [...by.entries()].sort((a, b) => a[0] - b[0])) {
    const row = {} as Record<StageKey, number>;
    for (const k of STAGE_KEYS) row[k] = median(g.map((r) => r[k]));
    out.set(d, row);
  }
  return out;
}
