// Compact Max test data for the Home dashboard (metrics/sweep-max.json).

type Obj = Record<string, unknown>;

export interface MaxSize {
  digits: number;
  passed: boolean;
  solved: number;
  total: number;
  failures: string[];
  /**
   * Median, minimum and maximum inner time over the solved vectors.
   */
  elapsed_ms: { median: number; min: number; max: number } | null;
  /**
   * Highest peak resident memory over every vector recorded at this size.
   */
  peak_rss_mb: number | null;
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
              const e = s.elapsed_ms as MaxSize['elapsed_ms'] | undefined;
              const mem = ((s.vectors ?? []) as Obj[])
                .map((v) => v.peak_rss_mb)
                .filter((v): v is number => typeof v === 'number' && Number.isFinite(v));
              return {
                digits: s.digits as number,
                passed: Boolean(s.passed),
                solved: s.solved as number,
                total: s.total as number,
                failures: (s.failures ?? []) as string[],
                elapsed_ms: e ? { median: e.median, min: e.min, max: e.max } : null,
                peak_rss_mb: mem.length ? Math.max(...mem) : null,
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
