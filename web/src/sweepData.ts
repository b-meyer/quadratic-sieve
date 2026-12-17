// Derived data for the Metrics dashboard: samples, digit buckets, speedups, parity and heat-map aggregation.
// Every number here is computed from metrics/runs.json (cold, one process per vector) or
// metrics/sweep.json (warm, one batch process per language); nothing is synthesised.
import type { Counters, LangSummary, Run, Stage, StageMs, Status, SweepDoc, SweepLang, VectorResult } from "./metrics";
import { COUNTER_KEYS, STAGES } from "./metrics";

export type Source = "warm" | "cold";
export type Metric = "inner" | "wall";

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
  min: number;
  max: number;
  count: number;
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
    .filter((v) => v.status === "ok" && v.elapsed_ms != null && v.wall_ms != null)
    .map((v) => ({ id: v.id, digits: v.digits, n: v.n, inner: v.elapsed_ms!, wall: v.wall_ms!, stage: v.stage_ms ?? null, counters: v.counters ?? null }));
}

function coldSamples(l: LangSummary | undefined): Sample[] {
  return (l?.vectors ?? [])
    .filter((v) => v.kind === "semiprime" && (v.status === "PASS" || v.status === "XPASS") && v.inner_ms != null && v.wall_ms != null && v.digits != null)
    .map((v) => ({ id: v.id, digits: v.digits!, n: v.n, inner: v.inner_ms!, wall: v.wall_ms!, stage: v.stage_ms ?? null, counters: v.counters ?? null }));
}

/** Timed semiprime samples per language: warm = sweep ladder, cold = conformance run (fresh process per vector). */
export function samplesFor(source: Source, langs: string[], run: Run | null, sweep: SweepDoc | null): Record<string, Sample[]> {
  const out: Record<string, Sample[]> = {};
  for (const name of langs) out[name] = source === "warm" ? warmSamples(sweep?.languages[name]) : coldSamples(run?.languages[name]);
  return out;
}

export function bucketize(samples: Sample[], metric: Metric): Bucket[] {
  const by = new Map<number, number[]>();
  for (const s of samples) {
    const v = metric === "inner" ? s.inner : s.wall;
    if (!(v > 0)) continue;
    (by.get(s.digits) ?? by.set(s.digits, []).get(s.digits)!).push(v);
  }
  return [...by.entries()]
    .sort((a, b) => a[0] - b[0])
    .map(([digits, vs]) => ({ digits, med: median(vs), min: Math.min(...vs), max: Math.max(...vs), count: vs.length }));
}

/** Languages that have at least one sample in the chosen source. */
export function activeLangs(langs: string[], data: Record<string, Sample[]>): string[] {
  return langs.filter((l) => (data[l] ?? []).length > 0);
}

export interface RatioPoint { digits: number; med: number; min: number; max: number; count: number }

/** Per-digit-bucket ratio time(lang) / time(base), over vectors both solved (paired by id). */
export function ratioSeries(a: Sample[], base: Sample[], metric: Metric): RatioPoint[] {
  const baseById = new Map(base.map((s) => [s.id, s]));
  const by = new Map<number, number[]>();
  for (const s of a) {
    const b = baseById.get(s.id);
    if (!b) continue;
    const x = metric === "inner" ? s.inner : s.wall;
    const y = metric === "inner" ? b.inner : b.wall;
    if (!(x > 0 && y > 0)) continue;
    (by.get(s.digits) ?? by.set(s.digits, []).get(s.digits)!).push(x / y);
  }
  return [...by.entries()]
    .sort((p, q) => p[0] - q[0])
    .map(([digits, rs]) => ({ digits, med: median(rs), min: Math.min(...rs), max: Math.max(...rs), count: rs.length }));
}

/** L_N[1/2, 1] ~ exp(sqrt(ln N * ln ln N)) for an N with `digits` digits. */
export function lnShape(digits: number): number {
  const lnN = digits * Math.LN10;
  return Math.exp(Math.sqrt(lnN * Math.log(lnN)));
}

/** The warm sweep as a Run-shaped document, so the vector table can show it like a conformance run. */
export function sweepAsRun(sweep: SweepDoc): Run {
  const languages: Record<string, LangSummary> = {};
  for (const [name, l] of Object.entries(sweep.languages)) {
    const vectors: VectorResult[] = l.vectors
      .filter((v) => v.status !== "skipped")
      .map((v) => ({
        id: v.id, n: v.n, digits: v.digits, kind: "semiprime", tier: "sweep",
        status: (v.status === "ok" ? "PASS" : v.status === "timeout" ? "TIMEOUT" : "FAIL") as Status,
        inner_ms: v.elapsed_ms ?? null, wall_ms: v.wall_ms ?? null, factors: null, error: v.error ?? null,
        stage_ms: v.stage_ms ?? null, counters: v.counters ?? null,
      }));
    const ok = vectors.filter((v) => v.status === "PASS").length;
    languages[name] = { version: l.version, pass: ok, xpass: 0, xfail: 0, fail: vectors.length - ok, timeout: vectors.filter((v) => v.status === "TIMEOUT").length, total: vectors.length, wall_ms: 0, inner_ms: 0, vectors };
  }
  return {
    id: sweep.id ?? "sweep", recorded_at: sweep.recorded_at ?? "", git_commit: sweep.git_commit ?? null, git_subject: null,
    spec_version: null, tier: "sweep", note: sweep.note ?? null, machine: sweep.machine ?? { os: "", arch: "", cpu: null }, languages,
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

interface Counted { id: string; digits: number | null; counters: Counters }

/** Compare counters of every language with the first (reference) one, vector by vector. */
export function parity(byLang: Record<string, Counted[]>, langs: string[]): ParityReport {
  const ref = langs[0];
  const report: ParityReport = { compared: 0, diffs: [] };
  if (langs.length < 2) return report;
  const maps = Object.fromEntries(langs.map((l) => [l, new Map((byLang[l] ?? []).map((v) => [v.id, v]))]));
  for (const base of byLang[ref] ?? []) {
    let comparedHere = false;
    for (const l of langs.slice(1)) {
      const other = maps[l].get(base.id);
      if (!other) continue;
      comparedHere = true;
      const keys = COUNTER_KEYS.filter((k) => base.counters[k] !== other.counters[k]);
      if (keys.length) {
        const values: Divergence["values"] = {};
        for (const k of keys) values[k] = [base.counters[k], other.counters[k]];
        report.diffs.push({ id: base.id, digits: base.digits, lang: l, ref, keys, values });
      }
    }
    if (comparedHere) report.compared++;
  }
  return report;
}

export function countedFromSweep(sweep: SweepDoc | null, langs: string[]): Record<string, Counted[]> {
  const out: Record<string, Counted[]> = {};
  for (const l of langs) out[l] = (sweep?.languages[l]?.vectors ?? []).filter((v) => v.status === "ok" && v.counters).map((v) => ({ id: v.id, digits: v.digits, counters: v.counters! }));
  return out;
}

export function countedFromRun(run: Run | null, langs: string[]): Record<string, Counted[]> {
  const out: Record<string, Counted[]> = {};
  for (const l of langs) out[l] = (run?.languages[l]?.vectors ?? []).filter((v) => (v.status === "PASS" || v.status === "XPASS") && v.counters).map((v) => ({ id: v.id, digits: v.digits, counters: v.counters! }));
  return out;
}

export function fmtDiff(d: Divergence): string {
  return d.keys.map((k) => `${k}: ${d.values[k]![0]} vs ${d.values[k]![1]}`).join(", ");
}

// --- heat-map -------------------------------------------------------------------------------
export type Scope = "ge12" | "conf" | `d${number}`;

export interface HeatRow {
  lang: string;
  vectors: number;
  totalMs: number;
  stages: Record<Stage, { ms: number; pct: number }>;
  counters: Counters | null; // medians over the scope
  divergent: Partial<Record<keyof Counters, number>>; // vectors that differ from the reference, per counter
  divergentVectors: number;
}

export function scopeSamples(scope: Scope, name: string, run: Run | null, sweep: SweepDoc | null): Sample[] {
  if (scope === "conf") {
    return (run?.languages[name]?.vectors ?? [])
      .filter((v) => (v.status === "PASS" || v.status === "XPASS") && v.stage_ms && v.inner_ms != null)
      .map((v) => ({ id: v.id, digits: v.digits ?? 0, n: v.n, inner: v.inner_ms!, wall: v.wall_ms ?? 0, stage: v.stage_ms ?? null, counters: v.counters ?? null }));
  }
  const all = warmSamples(sweep?.languages[name]);
  if (scope === "ge12") return all.filter((s) => s.digits >= 12);
  const d = Number(scope.slice(1));
  return all.filter((s) => s.digits === d);
}

export function heatRows(scope: Scope, langs: string[], run: Run | null, sweep: SweepDoc | null): HeatRow[] {
  const per = Object.fromEntries(langs.map((l) => [l, scopeSamples(scope, l, run, sweep)]));
  const ref = langs[0];
  const refById = new Map((per[ref] ?? []).map((s) => [s.id, s]));
  return langs.map((lang) => {
    const samples = per[lang].filter((s) => s.stage);
    const sums = Object.fromEntries(STAGES.map((st) => [st, samples.reduce((a, s) => a + s.stage![st], 0)])) as Record<Stage, number>;
    const total = STAGES.reduce((a, st) => a + sums[st], 0);
    const stages = Object.fromEntries(STAGES.map((st) => [st, { ms: sums[st], pct: total > 0 ? (sums[st] / total) * 100 : 0 }])) as HeatRow["stages"];
    // Counters are medians over the vectors that actually reached the sieve (guard-answered vectors are all zero).
    const sieved = samples.filter((s) => s.counters && s.counters.B > 0);
    const withC = sieved.length ? sieved : samples.filter((s) => s.counters);
    const counters = withC.length
      ? (Object.fromEntries(COUNTER_KEYS.map((k) => [k, median(withC.map((s) => s.counters![k]))])) as unknown as Counters)
      : null;
    const divergent: HeatRow["divergent"] = {};
    let divergentVectors = 0;
    if (lang !== ref) {
      for (const s of samples.filter((x) => x.counters)) {
        const b = refById.get(s.id);
        if (!b?.counters) continue;
        const keys = COUNTER_KEYS.filter((k) => b.counters![k] !== s.counters![k]);
        if (keys.length) divergentVectors++;
        for (const k of keys) divergent[k] = (divergent[k] ?? 0) + 1;
      }
    }
    return { lang, vectors: samples.length, totalMs: total, stages, counters, divergent, divergentVectors };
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
  return { bg: `rgb(${c[0]}, ${c[1]}, ${c[2]})`, fg: lum > 0.55 ? "#161616" : "#ffffff" };
}

export const HEAT_STOPS = [0, 1, 5, 15, 35, 60, 100];
