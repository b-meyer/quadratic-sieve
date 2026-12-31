// Derived data for the Metrics dashboard: samples, digit buckets, speedups and parity.
// Every number here is computed from metrics/runs.json (cold, one process per vector) or
// metrics/sweep.json (warm, one batch process per language); nothing is synthesised.
import type {
  Counters,
  LangSummary,
  Run,
  Spread,
  StageMs,
  Status,
  SweepDoc,
  SweepLang,
  Tier,
  VectorResult,
} from './metrics';
import { COUNTER_KEYS, STAGES } from './metrics';
import { avgFamily, familyMembers, isAvgKey } from './runtimes';

export type Source = 'warm' | 'cold';
export type Metric = 'inner' | 'wall';

export interface Sample {
  id: string;
  digits: number;
  n: string;
  inner: number;
  wall: number;
  stage: StageMs | null;
  counters: Counters | null;
  /**
   * Schema v2 sweeps: CPU time (ms) and peak resident memory (MB) of the vector's process.
   */
  cpu?: number;
  rss?: number;
}

export interface Bucket {
  digits: number;
  med: number;
  mean: number;
  min: number;
  max: number;
  /**
   * Vectors the statistics are over (after trimming)
   */
  count: number;
  /**
   * Vectors solved in the bucket before trimming.
   */
  raw: number;
}

/**
 * "3–20d ×10 (fastest + slowest trimmed) · 21–35d ×5 · 36–45d ×3"
 */
export function describeTiers(tiers: Tier[] | undefined): string {
  if (!tiers?.length) return '';
  // Single-digit tiers with the same shape collapse: "12, 18, 24d ×3".
  const parts: string[] = [];
  for (let i = 0; i < tiers.length; i++) {
    const t = tiers[i];
    if (t.from === t.to) {
      const run = [t];
      while (
        i + 1 < tiers.length &&
        tiers[i + 1].from === tiers[i + 1].to &&
        tiers[i + 1].per_digit === t.per_digit &&
        tiers[i + 1].trim === t.trim
      )
        run.push(tiers[++i]);
      parts.push(`${run.map((r) => r.from).join(', ')}d ×${t.per_digit}`);
    } else
      parts.push(
        `${t.from}–${t.to}d ×${t.per_digit}${t.trim ? ` (fastest + slowest ${t.trim > 1 ? t.trim + ' ' : ''}trimmed)` : ''}`,
      );
  }
  return parts.join(' · ');
}

export function trimFor(tiers: Tier[] | undefined, digits: number): number {
  return tiers?.find((t) => t.from <= digits && digits <= t.to)?.trim ?? 0;
}

/**
 * Drop the `trim` fastest and `trim` slowest (by inner time) vectors of every trimming digit
 * bucket.
 */
export function trimSamples(samples: Sample[], tiers: Tier[] | undefined): Sample[] {
  if (!tiers?.some((t) => t.trim)) return samples;
  const by = new Map<number, Sample[]>();
  for (const s of samples) (by.get(s.digits) ?? by.set(s.digits, []).get(s.digits)!).push(s);
  const out: Sample[] = [];
  for (const [d, g] of by) {
    const trim = trimFor(tiers, d);
    if (trim && g.length > 2 * trim)
      out.push(...[...g].sort((a, b) => a.inner - b.inner).slice(trim, g.length - trim));
    else out.push(...g);
  }
  return out;
}

export function median(values: number[]): number {
  if (!values.length) return NaN;
  const s = [...values].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

export function geomean(values: number[]): number {
  const v = values.filter((x) => x > 0 && Number.isFinite(x));
  return v.length ? Math.exp(v.reduce((a, x) => a + Math.log(x), 0) / v.length) : NaN;
}

function warmSamples(l: SweepLang | undefined): Sample[] {
  return (l?.vectors ?? [])
    .filter((v) => v.status === 'ok' && v.elapsed_ms != null && v.wall_ms != null)
    .map((v) => ({
      id: v.id,
      digits: v.digits,
      n: v.n,
      inner: v.elapsed_ms!,
      wall: v.wall_ms!,
      stage: v.stage_ms ?? null,
      counters: v.counters ?? null,
      ...(v.cpu_ms != null ? { cpu: v.cpu_ms } : {}),
      ...(v.peak_rss_mb != null ? { rss: v.peak_rss_mb } : {}),
    }));
}

function coldSamples(l: LangSummary | undefined): Sample[] {
  return (l?.vectors ?? [])
    .filter(
      (v) =>
        v.kind === 'semiprime' &&
        (v.status === 'PASS' || v.status === 'XPASS') &&
        v.inner_ms != null &&
        v.wall_ms != null &&
        v.digits != null,
    )
    .map((v) => ({
      id: v.id,
      digits: v.digits!,
      n: v.n,
      inner: v.inner_ms!,
      wall: v.wall_ms!,
      stage: v.stage_ms ?? null,
      counters: v.counters ?? null,
    }));
}

/**
 * Family-average samples for an Avg-view key ("avg:<family>"): per vector id, the arithmetic mean
 * of inner time, wall time and each stage over the family's runtimes that solved that vector.
 * Counters are kept only when every contributing runtime recorded identical counters.
 */
function averageSamples(members: Sample[][]): Sample[] {
  const byId = new Map<string, Sample[]>();
  for (const list of members)
    for (const s of list) (byId.get(s.id) ?? byId.set(s.id, []).get(s.id)!).push(s);
  const out: Sample[] = [];
  for (const group of byId.values()) {
    const mean = (f: (s: Sample) => number) => group.reduce((a, s) => a + f(s), 0) / group.length;
    const staged = group.filter((s) => s.stage);
    const stage =
      staged.length === group.length
        ? (Object.fromEntries(
            STAGES.map((st) => [
              st,
              staged.reduce((a, s) => a + (s.stage![st] ?? 0), 0) / staged.length,
            ]),
          ) as StageMs)
        : null;
    const c0 = group[0].counters;
    const counters =
      c0 && group.every((s) => s.counters && COUNTER_KEYS.every((k) => s.counters![k] === c0[k]))
        ? c0
        : null;
    out.push({
      id: group[0].id,
      digits: group[0].digits,
      n: group[0].n,
      inner: mean((s) => s.inner),
      wall: mean((s) => s.wall),
      stage,
      counters,
      ...(group.every((s) => s.cpu != null) ? { cpu: mean((s) => s.cpu!) } : {}),
      ...(group.every((s) => s.rss != null) ? { rss: mean((s) => s.rss!) } : {}),
    });
  }
  return out.sort((a, b) => a.digits - b.digits);
}

/**
 * Timed semiprime samples per language: warm = sweep ladder, cold = conformance run (fresh process
 * per vector). Avg-view keys ("avg:<family>") aggregate every registered runtime of that family.
 */
export function samplesFor(
  source: Source,
  langs: string[],
  run: Run | null,
  sweep: SweepDoc | null,
): Record<string, Sample[]> {
  const raw = (name: string) =>
    source === 'warm' ? warmSamples(sweep?.languages[name]) : coldSamples(run?.languages[name]);
  const out: Record<string, Sample[]> = {};
  let universe: string[] | null = null;
  for (const name of langs) {
    if (isAvgKey(name)) {
      universe ??= [
        ...new Set([...Object.keys(run?.languages ?? {}), ...Object.keys(sweep?.languages ?? {})]),
      ];
      out[name] = averageSamples(familyMembers(universe, avgFamily(name)).map(raw));
    } else out[name] = raw(name);
  }
  return out;
}

/**
 * Number of vectors attempted (not skipped) for a target, or for every member of an Avg-view family
 * key (max over members).
 */
export function attemptedFor(
  source: Source,
  name: string,
  run: Run | null,
  sweep: SweepDoc | null,
): number {
  const one = (n: string) =>
    source === 'warm'
      ? (sweep?.languages[n]?.vectors ?? []).filter((v) => v.status !== 'skipped').length
      : (run?.languages[n]?.vectors.filter((v) => v.kind === 'semiprime').length ?? 0);
  if (!isAvgKey(name)) return one(name);
  const universe = [
    ...new Set([...Object.keys(run?.languages ?? {}), ...Object.keys(sweep?.languages ?? {})]),
  ];
  return Math.max(0, ...familyMembers(universe, avgFamily(name)).map(one));
}

/**
 * Per-digit statistics (median, mean, min, max); trimming tiers drop the fastest and slowest vector
 * first.
 */
export function bucketize(samples: Sample[], metric: Metric, tiers?: Tier[]): Bucket[] {
  const by = new Map<number, Sample[]>();
  for (const s of samples) {
    if (!((metric === 'inner' ? s.inner : s.wall) > 0)) continue;
    (by.get(s.digits) ?? by.set(s.digits, []).get(s.digits)!).push(s);
  }
  return [...by.entries()]
    .sort((a, b) => a[0] - b[0])
    .map(([digits, g]) => {
      const kept = trimSamples(g, tiers);
      const vs = kept.map((s) => (metric === 'inner' ? s.inner : s.wall));
      return {
        digits,
        med: median(vs),
        mean: vs.reduce((a, v) => a + v, 0) / vs.length,
        min: Math.min(...vs),
        max: Math.max(...vs),
        count: vs.length,
        raw: g.length,
      };
    });
}

/**
 * Recorded per-digit statistics of one sweep language (schema v2: 95% CI over repeated runs, CPU,
 * memory), keyed by digit count. Empty for v1 files and for Avg-view keys.
 */
export function recordedBuckets(
  sweep: SweepDoc | null,
  lang: string,
  metric: Metric,
): Map<number, Spread> {
  const out = new Map<number, Spread>();
  for (const b of sweep?.languages[lang]?.buckets ?? []) {
    const st = metric === 'inner' ? b.elapsed_ms : b.wall_ms;
    if (st && st.ci95_low != null && st.ci95_high != null) out.set(b.digits, st);
  }
  return out;
}

/**
 * The median of a sample field over the samples that have it (null when none do).
 */
export function medianOf(samples: Sample[], f: (s: Sample) => number | undefined): number | null {
  const vs = samples.map(f).filter((v): v is number => v != null && Number.isFinite(v));
  return vs.length ? median(vs) : null;
}

/**
 * Languages that have at least one sample in the chosen source.
 */
export function activeLangs(langs: string[], data: Record<string, Sample[]>): string[] {
  return langs.filter((l) => (data[l] ?? []).length > 0);
}

export interface RatioPoint {
  digits: number;
  med: number;
  min: number;
  max: number;
  count: number;
  raw: number;
}

/**
 * Per-digit-bucket ratio time(lang) / time(base), over vectors both solved (paired by id).
 */
export function ratioSeries(
  a: Sample[],
  base: Sample[],
  metric: Metric,
  tiers?: Tier[],
): RatioPoint[] {
  const baseById = new Map(base.map((s) => [s.id, s]));
  const by = new Map<number, number[]>();
  for (const s of a) {
    const b = baseById.get(s.id);
    if (!b) continue;
    const x = metric === 'inner' ? s.inner : s.wall;
    const y = metric === 'inner' ? b.inner : b.wall;
    if (!(x > 0 && y > 0)) continue;
    (by.get(s.digits) ?? by.set(s.digits, []).get(s.digits)!).push(x / y);
  }
  return [...by.entries()]
    .sort((p, q) => p[0] - q[0])
    .map(([digits, all]) => {
      const trim = trimFor(tiers, digits);
      const rs =
        trim && all.length > 2 * trim
          ? [...all].sort((p, q) => p - q).slice(trim, all.length - trim)
          : all;
      return {
        digits,
        med: median(rs),
        min: Math.min(...rs),
        max: Math.max(...rs),
        count: rs.length,
        raw: all.length,
      };
    });
}

/**
 * L_N[1/2, 1] ~ exp(sqrt(ln N * ln ln N)) for an N with `digits` digits.
 */
export function lnShape(digits: number): number {
  const lnN = digits * Math.LN10;
  return Math.exp(Math.sqrt(lnN * Math.log(lnN)));
}

/**
 * The warm sweep as a Run-shaped document, so the vector table can show it like a conformance run.
 */
export function sweepAsRun(sweep: SweepDoc): Run {
  const languages: Record<string, LangSummary> = {};
  for (const [name, l] of Object.entries(sweep.languages)) {
    const vectors: VectorResult[] = l.vectors
      .filter((v) => v.status !== 'skipped')
      .map((v) => ({
        id: v.id,
        n: v.n,
        digits: v.digits,
        kind: 'semiprime',
        tier: 'sweep',
        status: (v.status === 'ok'
          ? 'PASS'
          : v.status === 'timeout'
            ? 'TIMEOUT'
            : 'FAIL') as Status,
        inner_ms: v.elapsed_ms ?? null,
        wall_ms: v.wall_ms ?? null,
        factors: null,
        error: v.error ?? null,
        stage_ms: v.stage_ms ?? null,
        counters: v.counters ?? null,
        cpu_ms: v.cpu_ms ?? null,
        peak_rss_mb: v.peak_rss_mb ?? null,
      }));
    const ok = vectors.filter((v) => v.status === 'PASS').length;
    languages[name] = {
      version: l.version,
      pass: ok,
      xpass: 0,
      xfail: 0,
      fail: vectors.length - ok,
      timeout: vectors.filter((v) => v.status === 'TIMEOUT').length,
      total: vectors.length,
      wall_ms: 0,
      inner_ms: 0,
      vectors,
    };
  }
  return {
    id: sweep.id ?? 'sweep',
    recorded_at: sweep.recorded_at ?? '',
    git_commit: sweep.git_commit ?? null,
    git_subject: null,
    spec_version: null,
    tier: 'sweep',
    note: sweep.note ?? null,
    machine: sweep.machine ?? { os: '', arch: '', cpu: null },
    languages,
  };
}

// --- parity ---------------------------------------------------------------------------------
export interface Divergence {
  id: string;
  digits: number | null;
  lang: string;
  ref: string;
  keys: (keyof Counters)[];
  values: Partial<Record<keyof Counters, [number | undefined, number | undefined]>>; // [ref, lang]
}

export interface ParityReport {
  compared: number; // vectors with counters in every compared language
  diffs: Divergence[];
}

interface Counted {
  id: string;
  digits: number | null;
  counters: Counters;
}

/**
 * Counters (of all seven, `COUNTER_KEYS`) that differ between two results. A counter absent on
 * either side (older runs only recorded the first four) is not comparable and never counts as a
 * difference.
 */
export function counterDiffKeys(a: Counters, b: Counters): (keyof Counters)[] {
  return COUNTER_KEYS.filter((k) => a[k] != null && b[k] != null && a[k] !== b[k]);
}

/**
 * Compare counters of every language with the first (reference) one, vector by vector.
 */
export function parity(byLang: Record<string, Counted[]>, langs: string[]): ParityReport {
  const report: ParityReport = { compared: 0, diffs: [] };
  // Reference: the first target that has counted vectors here (a target not run on this source, e.g. a variant left
  // out of a best-per-family Full sweep, must not blank the comparison for the targets that were run).
  const ref = langs.find((l) => (byLang[l] ?? []).length > 0);
  if (ref == null || langs.length < 2) return report;
  const maps = Object.fromEntries(
    langs.map((l) => [l, new Map((byLang[l] ?? []).map((v) => [v.id, v]))]),
  );
  for (const base of byLang[ref] ?? []) {
    let comparedHere = false;
    for (const l of langs.slice(1)) {
      const other = maps[l].get(base.id);
      if (!other) continue;
      comparedHere = true;
      const keys = counterDiffKeys(base.counters, other.counters);
      if (keys.length) {
        const values: Divergence['values'] = {};
        for (const k of keys) values[k] = [base.counters[k], other.counters[k]];
        report.diffs.push({ id: base.id, digits: base.digits, lang: l, ref, keys, values });
      }
    }
    if (comparedHere) report.compared++;
  }
  return report;
}

export function countedFromSweep(
  sweep: SweepDoc | null,
  langs: string[],
): Record<string, Counted[]> {
  const out: Record<string, Counted[]> = {};
  for (const l of langs)
    out[l] = (sweep?.languages[l]?.vectors ?? [])
      .filter((v) => v.status === 'ok' && v.counters)
      .map((v) => ({ id: v.id, digits: v.digits, counters: v.counters! }));
  return out;
}

export function countedFromRun(run: Run | null, langs: string[]): Record<string, Counted[]> {
  const out: Record<string, Counted[]> = {};
  for (const l of langs)
    out[l] = (run?.languages[l]?.vectors ?? [])
      .filter((v) => (v.status === 'PASS' || v.status === 'XPASS') && v.counters)
      .map((v) => ({ id: v.id, digits: v.digits, counters: v.counters! }));
  return out;
}

/**
 * Wording for the recorded 95% CI: it pools the vectors of a digit bucket and their repeats.
 */
export const CI_LABEL = '95% CI (vectors × repeats pooled)';

/**
 * Per-vector timeout (s) of the sweep tier that covers `digits`, falling back to the sweep-wide
 * `timeout_s`.
 */
export function timeoutFor(sweep: SweepDoc | null | undefined, digits: number): number | null {
  const tier = sweep?.tiers?.find((t) => digits >= t.from && digits <= t.to);
  return tier?.timeout_s ?? sweep?.timeout_s ?? null;
}

/**
 * Repeats actually run for a language's digit bucket when fewer than the sweep's `repeats`, else
 * null. 1 repeat means no CI was recorded.
 */
export function reducedRepeats(
  sweep: SweepDoc | null | undefined,
  lang: string,
  digits: number,
): number | null {
  const n =
    sweep?.languages[lang]?.reduced_repeats?.[digits] ?? sweep?.reduced_repeats?.[lang]?.[digits];
  return n != null && n < (sweep?.repeats ?? Infinity) ? n : null;
}

/**
 * Tooltip line for a reduced-repeat bucket ("1 repeat, no CI").
 */
export function reducedRepeatsNote(n: number): string {
  return `${n} repeat${n === 1 ? '' : 's'}${n < 2 ? ', no CI' : ''}`;
}
