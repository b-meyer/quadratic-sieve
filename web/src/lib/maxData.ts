// Compact Max test data for the Home dashboard (metrics/sweep-max.json).

import type { SweepEnvironment } from '../metrics';
import type { DigitCounters } from './costModel';

type Obj = Record<string, unknown>;

/**
 * Median with range and, from repeated runs (schema v2), spread and the 95% CI of the mean.
 */
export interface MaxStat {
  median: number;
  min?: number;
  max?: number;
  stdev?: number;
  ci95_low?: number;
  ci95_high?: number;
  ci95_half?: number;
}

export interface MaxSize {
  digits: number;
  passed: boolean;
  solved: number;
  total: number;
  failures: string[];
  /**
   * Median, minimum and maximum inner time over the solved vectors.
   */
  elapsed_ms: MaxStat | null;
  /**
   * Highest peak resident memory over every vector recorded at this size.
   */
  peak_rss_mb: number | null;
  /**
   * Schema v2: CPU time (user + system) and utilisation (cpu_ms / wall_ms), median over the
   * vectors.
   */
  cpu_ms?: MaxStat | null;
  cpu_util?: MaxStat | null;
  /**
   * Schema v2: peak memory as a statistic over the vectors (`peak_rss_mb` stays the maximum).
   */
  rss?: MaxStat | null;
  /**
   * Median recorded B and fb_size counters across solved vectors at this size (for the cost model).
   */
  B?: number | null;
  fb_size?: number | null;
}

export interface MaxLanguage {
  key: string;
  family: string;
  target: string;
  label: string;
  version: string;
  threading: string;
  max_digits: number | null;
  ceiling_reached: boolean;
  first_fail_digits: number | null;
  first_fail_reasons: string[];
  mem_limit_mb: number | null;
  runtime_args: string[];
  sizes: MaxSize[];
}

export interface MaxDoc {
  recorded_at: string;
  timeout_s: number;
  start_digits: number;
  step: number;
  ceiling_digits: number;
  per_digit: number;
  failure_reasons: Record<string, string>;
  languages: MaxLanguage[];
  environment?: SweepEnvironment;
}

const STAT_KEYS = ['median', 'min', 'max', 'stdev', 'ci95_low', 'ci95_high', 'ci95_half'];

/**
 * A recorded statistic object reduced to the numeric fields the dashboard reads; null when absent.
 */
function projectStat(v: unknown): MaxStat | null {
  if (!v || typeof v !== 'object') return null;
  const o = v as Obj;
  if (typeof o.median !== 'number') return null;
  const out: Obj = {};
  for (const k of STAT_KEYS) if (typeof o[k] === 'number') out[k] = o[k];
  return out as unknown as MaxStat;
}

function pickEnv(env: Obj): SweepEnvironment {
  const out: Obj = {};
  for (const k of [
    'cpu_model',
    'cpu_cores',
    'ram_mb',
    'kernel',
    'os',
    'arch',
    'git_commit',
    'recorded_at',
    'load_avg_start',
    'load_avg_end',
    'runtimes',
  ])
    if (k in env) out[k] = env[k];
  return out;
}

/**
 * Projects the recorded Max test onto the fields the dashboard shows. Null when none is recorded.
 */
export function projectMax(doc: Obj | null | undefined): MaxDoc | null {
  if (!doc) return null;
  const languages = Object.entries((doc.languages ?? {}) as Record<string, Obj>);
  if (!languages.length) return null;
  const limits = (doc.mem_limits_mb ?? {}) as Record<string, number>;
  return {
    recorded_at: doc.recorded_at as string,
    timeout_s: doc.timeout_s as number,
    start_digits: doc.start_digits as number,
    step: doc.step as number,
    ceiling_digits: doc.ceiling_digits as number,
    per_digit: doc.per_digit as number,
    failure_reasons: (doc.failure_reasons ?? {}) as Record<string, string>,
    ...(doc.environment && typeof doc.environment === 'object'
      ? { environment: pickEnv(doc.environment as Obj) }
      : {}),
    languages: languages
      .filter(([, l]) => l.threading == null || l.threading === 'st')
      .map(([key, l]) => {
        const settings = (l.runtime_settings ?? {}) as { args?: string[] };
        return {
          key,
          family: l.family as string,
          target: (l.target ?? key) as string,
          label: l.label as string,
          version: l.version as string,
          threading: (l.threading ?? 'st') as string,
          max_digits: (l.max_digits ?? null) as number | null,
          ceiling_reached: Boolean(l.ceiling_reached),
          first_fail_digits: (l.first_fail_digits ?? null) as number | null,
          first_fail_reasons: (l.first_fail_reasons ?? []) as string[],
          mem_limit_mb: (l.mem_limit_mb ?? limits[key] ?? doc.mem_limit_mb ?? null) as
            | number
            | null,
          runtime_args: settings.args ?? [],
          sizes: ((l.sizes ?? []) as Obj[])
            .map((s): MaxSize => {
              const e = projectStat(s.elapsed_ms);
              const vecs = (s.vectors ?? []) as Obj[];
              const mem = vecs
                .map((v) => v.peak_rss_mb)
                .filter((v): v is number => typeof v === 'number' && Number.isFinite(v));
              const medCounter = (key: 'B' | 'fb_size'): number | null => {
                const xs = vecs
                  .map((v) => (v.counters as Obj | null | undefined)?.[key])
                  .filter((v): v is number => typeof v === 'number' && Number.isFinite(v))
                  .sort((a, b) => a - b);
                if (!xs.length) return null;
                const mid = xs.length >> 1;
                return xs.length % 2 ? xs[mid] : Math.round((xs[mid - 1] + xs[mid]) / 2);
              };
              return {
                digits: s.digits as number,
                passed: Boolean(s.passed),
                solved: s.solved as number,
                total: s.total as number,
                failures: (s.failures ?? []) as string[],
                elapsed_ms: e,
                peak_rss_mb: mem.length ? Math.max(...mem) : null,
                cpu_ms: projectStat(s.cpu_ms),
                cpu_util: projectStat(s.cpu_util),
                rss: projectStat(s.peak_rss_mb),
                B: medCounter('B'),
                fb_size: medCounter('fb_size'),
              };
            })
            .sort((a, b) => a.digits - b.digits),
        };
      }),
  };
}
/**
 * Memory in MB, shown as GB from 1000 MB up.
 */
export function fmtMem(mb: number | null | undefined): string {
  if (mb == null || !Number.isFinite(mb)) return '—';
  return mb >= 1000 ? (mb / 1000).toFixed(2) + ' GB' : mb.toFixed(mb >= 100 ? 0 : 1) + ' MB';
}

/**
 * Language families and variants in display order: most digits first, then fastest at their max.
 */
export function rankMax(doc: MaxDoc): MaxLanguage[] {
  function time(l: MaxLanguage): number {
    return l.sizes.find((s) => s.digits === l.max_digits)?.elapsed_ms?.median ?? Infinity;
  }
  return [...doc.languages].sort(
    (a, b) => (b.max_digits ?? -1) - (a.max_digits ?? -1) || time(a) - time(b),
  );
}

/**
 * One reference series from several per-language series that drop out at different sizes. The
 * series are chained by the median of the step ratios (size / nearest earlier size) of the
 * languages present at both sizes, anchored at the first size where the most languages are present
 * (the geometric mean there), so a slower language ending does not make the reference dip.
 */
export function chainedReference(
  series: { digits: number; v: number }[][],
): { digits: number; med: number }[] {
  const byLang = series.map((s) => new Map(s.filter((p) => p.v > 0).map((p) => [p.digits, p.v])));
  const digits = [...new Set(byLang.flatMap((m) => [...m.keys()]))].sort((a, b) => a - b);
  if (!digits.length) return [];
  const count = (d: number) => byLang.filter((m) => m.has(d)).length;
  const maxCount = Math.max(...digits.map(count));
  const anchor = digits.findIndex((d) => count(d) === maxCount);
  const vals = byLang.map((m) => m.get(digits[anchor])).filter((v): v is number => v != null);
  const ref = new Map<number, number>([
    [digits[anchor], Math.exp(vals.reduce((a, v) => a + Math.log(v), 0) / vals.length)],
  ]);
  function step(from: number, to: number): number | null {
    const ratios = byLang
      .filter((m) => m.has(from) && m.has(to))
      .map((m) => m.get(to)! / m.get(from)!)
      .sort((a, b) => a - b);
    if (!ratios.length) return null;
    const mid = Math.floor(ratios.length / 2);
    return ratios.length % 2 ? ratios[mid] : (ratios[mid - 1] + ratios[mid]) / 2;
  }
  // Each size links to the nearest already-referenced size that some language shares with it, so a
  // size only one language reaches (e.g. 63d) cannot cut the chain for the sizes above it.
  for (let i = anchor + 1; i < digits.length; i++)
    for (let j = i - 1; j >= anchor; j--) {
      const r = ref.has(digits[j]) ? step(digits[j], digits[i]) : null;
      if (r == null) continue;
      ref.set(digits[i], ref.get(digits[j])! * r);
      break;
    }
  for (let i = anchor - 1; i >= 0; i--)
    for (let j = i + 1; j <= anchor; j++) {
      const r = ref.has(digits[j]) ? step(digits[i], digits[j]) : null;
      if (r == null) continue;
      ref.set(digits[i], ref.get(digits[j])! / r);
      break;
    }
  return digits.filter((d) => ref.has(d)).map((d) => ({ digits: d, med: ref.get(d)! }));
}

/**
 * Extracts per-digit recorded { B, fbSize } from a MaxDoc (identical across conforming targets).
 */
export function maxCounterMap(doc: MaxDoc | null | undefined): Map<number, DigitCounters> {
  const out = new Map<number, DigitCounters>();
  if (!doc) return out;
  for (const l of doc.languages) {
    for (const s of l.sizes) {
      if (out.has(s.digits)) continue;
      if (s.B != null || s.fb_size != null) out.set(s.digits, { B: s.B, fbSize: s.fb_size });
    }
  }
  return out;
}
