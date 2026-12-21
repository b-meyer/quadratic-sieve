// Derived data for the Metrics dashboard: samples, digit buckets, speedups, parity and heat-map aggregation.
// Every number here is computed from metrics/runs.json (cold, one process per vector) or
// metrics/sweep.json (warm, one batch process per language); nothing is synthesised.
import type {
  Counters,
  LangSummary,
  Run,
  Stage,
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
  // Single-digit tiers (Quick bench anchors) with the same shape collapse: "12, 18, 24d ×3".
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
  values: Partial<Record<keyof Counters, [number, number]>>; // [ref, lang]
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
      const keys = COUNTER_KEYS.filter((k) => base.counters[k] !== other.counters[k]);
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

export function fmtDiff(d: Divergence): string {
  return d.keys.map((k) => `${k}: ${d.values[k]![0]} vs ${d.values[k]![1]}`).join(', ');
}

// --- heat-map -------------------------------------------------------------------------------
export type Scope = 'ge12' | 'max' | 'conf' | `d${number}`;

export interface HeatRow {
  lang: string;
  vectors: number;
  raw: number; // solved vectors before trimming
  totalMs: number;
  /**
   * Digits covered in this scope (min/max of the samples used); for `max` both equal the language's
   * ceiling.
   */
  from: number | null;
  to: number | null;
  stages: Record<Stage, { ms: number; pct: number }>;
  counters: Counters | null; // medians over the scope
  divergent: Partial<Record<keyof Counters, number>>; // vectors that differ from the reference, per counter
  divergentVectors: number;
}

export function scopeSamples(
  scope: Scope,
  name: string,
  run: Run | null,
  sweep: SweepDoc | null,
): Sample[] {
  if (scope === 'conf') {
    return (run?.languages[name]?.vectors ?? [])
      .filter(
        (v) => (v.status === 'PASS' || v.status === 'XPASS') && v.stage_ms && v.inner_ms != null,
      )
      .map((v) => ({
        id: v.id,
        digits: v.digits ?? 0,
        n: v.n,
        inner: v.inner_ms!,
        wall: v.wall_ms ?? 0,
        stage: v.stage_ms ?? null,
        counters: v.counters ?? null,
      }));
  }
  const all = warmSamples(sweep?.languages[name]);
  if (scope === 'ge12') {
    const top = sweep?.languages[name]?.max_digits_solved;
    return all.filter((s) => s.digits >= 12 && (top == null || s.digits <= top));
  }
  if (scope === 'max') {
    const top = sweep?.languages[name]?.max_digits_solved;
    return top == null ? [] : all.filter((s) => s.digits === top);
  }
  const d = Number(scope.slice(1));
  return all.filter((s) => s.digits === d);
}

/**
 * ScopeSamples with the sweep's trimming applied (fastest + slowest vector dropped in trimming
 * tiers).
 */
export function scopeSamplesTrimmed(
  scope: Scope,
  name: string,
  run: Run | null,
  sweep: SweepDoc | null,
): Sample[] {
  const all = scopeSamples(scope, name, run, sweep);
  return scope === 'conf' ? all : trimSamples(all, sweep?.tiers);
}

export function heatRows(
  scope: Scope,
  langs: string[],
  run: Run | null,
  sweep: SweepDoc | null,
): HeatRow[] {
  const rawPer = Object.fromEntries(langs.map((l) => [l, scopeSamples(scope, l, run, sweep)]));
  const per = Object.fromEntries(langs.map((l) => [l, scopeSamplesTrimmed(scope, l, run, sweep)]));
  const ref = langs[0];
  // Per-language ceilings are different digit buckets — comparing counters across them is meaningless.
  const compareParity = scope !== 'max';
  const refById = new Map((compareParity ? rawPer[ref] : []).map((s) => [s.id, s]));
  return langs.map((lang) => {
    const samples = per[lang].filter((s) => s.stage);
    const raw = rawPer[lang];
    const digits = raw.map((s) => s.digits);
    const sums = Object.fromEntries(
      STAGES.map((st) => [st, samples.reduce((a, s) => a + s.stage![st], 0)]),
    ) as Record<Stage, number>;
    const total = STAGES.reduce((a, st) => a + sums[st], 0);
    const stages = Object.fromEntries(
      STAGES.map((st) => [st, { ms: sums[st], pct: total > 0 ? (sums[st] / total) * 100 : 0 }]),
    ) as HeatRow['stages'];
    // Counters are medians over the vectors that actually reached the sieve (guard-answered vectors are all zero).
    const sieved = samples.filter((s) => s.counters && s.counters.B > 0);
    const withC = sieved.length ? sieved : samples.filter((s) => s.counters);
    const counters = withC.length
      ? (Object.fromEntries(
          COUNTER_KEYS.map((k) => [k, median(withC.map((s) => s.counters![k]))]),
        ) as unknown as Counters)
      : null;
    const divergent: HeatRow['divergent'] = {};
    let divergentVectors = 0;
    if (compareParity && lang !== ref) {
      for (const s of samples.filter((x) => x.counters)) {
        const b = refById.get(s.id);
        if (!b?.counters) continue;
        const keys = COUNTER_KEYS.filter((k) => b.counters![k] !== s.counters![k]);
        if (keys.length) divergentVectors++;
        for (const k of keys) divergent[k] = (divergent[k] ?? 0) + 1;
      }
    }
    return {
      lang,
      vectors: samples.length,
      raw: raw.length,
      totalMs: total,
      from: digits.length ? Math.min(...digits) : null,
      to: digits.length ? Math.max(...digits) : null,
      stages,
      counters,
      divergent,
      divergentVectors,
    };
  });
}

// Perceptual sequential ramp (inferno-like) over sqrt(pct) so small stages stay distinguishable
// while a 95 % sieve still reads as the hottest cell on one shared 0-100 % scale.
const RAMP: [number, [number, number, number]][] = [
  [0, [27, 32, 64]],
  [0.25, [76, 42, 123]],
  [0.5, [178, 54, 95]],
  [0.75, [242, 116, 44]],
  [1, [255, 210, 63]],
];

export function heatColor(pct: number): { bg: string; fg: string } {
  const t = Math.sqrt(Math.min(Math.max(pct, 0), 100) / 100);
  let i = 0;
  while (i < RAMP.length - 2 && t > RAMP[i + 1][0]) i++;
  const [t0, c0] = RAMP[i];
  const [t1, c1] = RAMP[i + 1];
  const f = (t - t0) / (t1 - t0);
  const c = c0.map((v, k) => Math.round(v + (c1[k] - v) * f));
  const lum = (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) / 255;
  return { bg: `rgb(${c[0]}, ${c[1]}, ${c[2]})`, fg: lum > 0.55 ? '#161616' : '#ffffff' };
}

export const HEAT_STOPS = [0, 1, 5, 15, 35, 60, 100];
