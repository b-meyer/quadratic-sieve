// Live per-target numbers for the Variants page, derived from metrics/runs.json + metrics/sweep.json.
import type { Counters, Run, SweepDoc } from './metrics';
import { countedFromRun, countedFromSweep, geomean, samplesFor } from './sweepData';

/**
 * The 7 algorithmic counters (core/spec/cli.md `stats.counters`) compared for parity.
 */
export const COUNTER_KEYS_FULL = [
  'B',
  'fb_size',
  'relations',
  'deps_tried',
  'partial_relations',
  'combined_relations',
  'polys',
] as const;

export interface TargetStats {
  pass: number;
  total: number;
  /**
   * Vectors whose counters differ from the reference target (null = nothing to compare).
   */
  counterDiffs: number | null;
  compared: number;
  /**
   * Geometric mean inner time (ms) over the shared >= 12 digit Full-sweep vectors.
   */
  geoMs: number | null;
  /**
   * GeoMs / fastest geoMs (1 = fastest).
   */
  multiplier: number | null;
}

export const MIN_DIGITS = 12;

type Counted = Record<string, { id: string; counters: Counters }[]>;

function countDiffs(byLang: Counted, names: string[], ref: string, into: Map<string, number>) {
  const refVecs = new Map((byLang[ref] ?? []).map((v) => [v.id, v.counters]));
  for (const name of names) {
    if (name === ref) continue;
    for (const v of byLang[name] ?? []) {
      const base = refVecs.get(v.id);
      if (!base) continue;
      const a = base as unknown as Record<string, number | undefined>;
      const b = v.counters as unknown as Record<string, number | undefined>;
      if (COUNTER_KEYS_FULL.some((k) => a[k] !== b[k])) into.set(name, (into.get(name) ?? 0) + 1);
    }
  }
}

export function computeStats(
  names: string[],
  run: Run | null,
  sweep: SweepDoc | null,
): Record<string, TargetStats> {
  const out: Record<string, TargetStats> = {};

  // Conformance: latest recorded run.
  for (const n of names) {
    const l = run?.languages[n];
    if (l) out[n] = blank(l.pass + (l.xpass ?? 0), l.total);
  }

  // Parity: reference = c-gcc14 when it has counters, else the first target that has any.
  const runCounted = countedFromRun(run, names);
  const sweepCounted = countedFromSweep(sweep, names);
  const ref =
    ['c-gcc14', ...names].find(
      (n) => (runCounted[n]?.length ?? 0) > 0 || (sweepCounted[n]?.length ?? 0) > 0,
    ) ?? null;
  if (ref) {
    const diffs = new Map<string, number>();
    countDiffs(runCounted, names, ref, diffs);
    countDiffs(sweepCounted, names, ref, diffs);
    for (const n of names) {
      const compared =
        n === ref
          ? 0
          : intersect(runCounted[ref], runCounted[n]) +
            intersect(sweepCounted[ref], sweepCounted[n]);
      if (!out[n]) out[n] = blank(0, 0);
      out[n].compared = compared;
      out[n].counterDiffs = n === ref ? 0 : compared > 0 ? (diffs.get(n) ?? 0) : null;
    }
  }

  // Speed: geomean inner time over Full-sweep vectors of >= 12 digits that every target solved.
  const samples = samplesFor('warm', names, null, sweep);
  const solved = names.filter((n) => (samples[n] ?? []).length > 0);
  if (solved.length) {
    let common = null as Set<string> | null;
    for (const n of solved) {
      const ids = new Set(samples[n].filter((s) => s.digits >= MIN_DIGITS).map((s) => s.id));
      common = common ? new Set([...common].filter((id) => ids.has(id))) : ids;
    }
    const geo = new Map<string, number>();
    if (common && common.size) {
      for (const n of solved) {
        const g = geomean(samples[n].filter((s) => common.has(s.id)).map((s) => s.inner));
        if (Number.isFinite(g)) geo.set(n, g);
      }
    }
    const best = Math.min(...geo.values());
    for (const [n, g] of geo) {
      out[n] ??= blank(0, 0);
      out[n].geoMs = g;
      out[n].multiplier = g / best;
    }
  }
  return out;
}

function blank(pass: number, total: number): TargetStats {
  return { pass, total, counterDiffs: null, compared: 0, geoMs: null, multiplier: null };
}

function intersect(a: { id: string }[] | undefined, b: { id: string }[] | undefined): number {
  if (!a || !b) return 0;
  const ids = new Set(a.map((v) => v.id));
  return b.filter((v) => ids.has(v.id)).length;
}

export interface Rollup {
  count: number;
  pass: number;
  total: number;
  minMult: number | null;
  maxMult: number | null;
}

/**
 * Roll up the stats of a set of target keys (a node's descendants) for collapsed-node summaries.
 */
export function rollup(keys: string[], stats: Record<string, TargetStats>): Rollup {
  const r: Rollup = { count: keys.length, pass: 0, total: 0, minMult: null, maxMult: null };
  for (const k of keys) {
    const s = stats[k];
    if (!s) continue;
    r.pass += s.pass;
    r.total += s.total;
    if (s.multiplier != null) {
      r.minMult = r.minMult == null ? s.multiplier : Math.min(r.minMult, s.multiplier);
      r.maxMult = r.maxMult == null ? s.multiplier : Math.max(r.maxMult, s.multiplier);
    }
  }
  return r;
}

export function rollupText(r: Rollup): string {
  const parts = [`${r.count} ${r.count === 1 ? 'runtime' : 'runtimes'}`];
  if (r.total) parts.push(`${r.pass}/${r.total}`);
  if (r.minMult != null && r.maxMult != null) {
    const a = r.minMult.toFixed(2);
    const b = r.maxMult.toFixed(2);
    parts.push(a === b ? `${a}×` : `${a}–${b}×`);
  }
  return parts.join(' · ');
}
