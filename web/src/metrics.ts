import { colorFor } from './runtimes';
import { fmtTime } from './units';

// Shared types and helpers for the QSP metrics schema (metrics/runs.json, schema_version 1).

export type Status = 'PASS' | 'XPASS' | 'XFAIL' | 'FAIL' | 'TIMEOUT';

export const STAGES = ['guards', 'factor_base', 'sieve', 'gf2', 'extract'] as const;
export type Stage = (typeof STAGES)[number];
export type StageMs = Record<Stage, number>;
export const STAGE_LABELS: Record<Stage, string> = {
  guards: 'Guards',
  factor_base: 'Factor Base',
  sieve: 'Sieve',
  gf2: 'GF(2)',
  extract: 'Extract',
};

/**
 * Algorithmic counters (core/spec/cli.md `stats.counters`): identical across conforming
 * implementations.
 */
export interface Counters {
  B: number;
  fb_size: number;
  relations: number;
  deps_tried: number;
  /**
   * Absent on runs recorded before the sparse-relation counters (only the first four exist there).
   */
  partial_relations?: number;
  combined_relations?: number;
  polys?: number;
}
export const COUNTER_KEYS: (keyof Counters)[] = [
  'B',
  'fb_size',
  'relations',
  'deps_tried',
  'partial_relations',
  'combined_relations',
  'polys',
];
export interface VectorResult {
  id: string;
  n: string;
  digits: number | null;
  kind: string;
  tier: string;
  status: Status;
  inner_ms: number | null;
  wall_ms: number | null;
  factors: string[] | null;
  error: string | null;
  stage_ms?: StageMs | null;
  counters?: Counters | null;
  /**
   * Sweep rows of schema v2: CPU time (ms) and peak resident memory (MB).
   */
  cpu_ms?: number | null;
  peak_rss_mb?: number | null;
}

export type SweepStatus = 'ok' | 'failed' | 'timeout' | 'crash' | 'skipped';

export interface SweepVector {
  id: string;
  digits: number;
  /**
   * Seed this vector was drawn from (multi-seed sweeps)
   */
  seed?: number;
  n: string;
  status: SweepStatus;
  error?: string | null;
  reason?: string;
  elapsed_ms?: number;
  wall_ms?: number;
  /**
   * Schema v2: CPU time (user + system), CPU utilisation (cpu_ms / wall_ms) and peak resident
   * memory.
   */
  cpu_ms?: number;
  cpu_util?: number;
  peak_rss_mb?: number;
  stage_ms?: StageMs | null;
  counters?: Counters | null;
}

/**
 * Repeated-run statistics (schema v2): median, spread and the 95% confidence interval of the mean.
 */
export interface Spread {
  n?: number;
  median: number;
  stdev?: number;
  ci95_low?: number;
  ci95_high?: number;
  ci95_half?: number;
}

/**
 * One digit bucket of a sweep language (schema v2; absent on v1 files).
 */
export interface SweepBucket {
  digits: number;
  elapsed_ms?: Spread;
  wall_ms?: Spread;
  cpu_ms?: Spread;
  cpu_util?: Spread;
  peak_rss_mb?: Spread;
}

/**
 * Per-digit resource medians of one language (columnar: `digits[i]` pairs with `field[i]`). The
 * medians are over the vectors solved at that digit count (each vector's own repeat median).
 */
export interface SweepResources {
  digits: number[];
  rss_mb?: (number | null)[];
  minflt?: (number | null)[];
  majflt?: (number | null)[];
  nvcsw?: (number | null)[];
  nivcsw?: (number | null)[];
}
export const RESOURCE_KEYS = ['rss_mb', 'minflt', 'majflt', 'nvcsw', 'nivcsw'] as const;

/**
 * Whole-process resource usage of one language's sweep (schema v2).
 */
export interface SweepRusage {
  repeats?: number;
  cpu_ms?: Spread;
  cpu_util?: Spread;
  peak_rss_mb?: Spread;
  wall_ms?: Spread;
}

export interface SweepEnvironment {
  cpu_model?: string;
  cpu_cores?: number;
  ram_mb?: number;
  kernel?: string;
  os?: string;
  arch?: string;
  hostname?: string;
  git_commit?: string;
  recorded_at?: string;
  load_avg_start?: number[];
  load_avg_end?: number[];
  runtimes?: Record<string, string>;
}

export interface SweepLang {
  /**
   * Core/langs.json metadata (absent on runs recorded before multi-runtime targets).
   */
  family?: string;
  label?: string;
  runtime?: string | null;
  headline?: boolean;
  version: string | null;
  max_digits_solved: number | null;
  cutoff_digits: number | null;
  vectors: SweepVector[];
  /**
   * Schema v2: per-digit statistics with 95% CI, CPU and memory.
   */
  buckets?: SweepBucket[];
  rusage?: SweepRusage;
  /**
   * Per-digit memory / page-fault / context-switch medians (schema v3 bundle).
   */
  resources?: SweepResources;
  /**
   * Digit -> repeats actually run where fewer than `SweepDoc.repeats` (no CI at 1 repeat).
   */
  reduced_repeats?: Record<string, number>;
}

/**
 * One sweep tier: vectors per digit and how many fastest + slowest are trimmed from bucket
 * statistics.
 */
export interface Tier {
  from: number;
  to: number;
  per_digit: number;
  trim: number;
  /**
   * Per-vector timeout of this tier (falls back to `SweepDoc.timeout_s`).
   */
  timeout_s?: number;
  /**
   * Repeats run for the slowest runtimes in this tier.
   */
  slow_repeats?: number;
}

/**
 * Ratio of two targets (`a` / `b`, inner time) per digit: median over vectors with a seeded
 * bootstrap 95% CI (UI bundle schema 3).
 */
export interface VariantPair {
  id: string;
  family: string;
  label: string;
  a: string;
  b: string;
  points: { digits: number; median: number; ci95_low: number; ci95_high: number; n: number }[];
}

/**
 * Per-digit algorithmic work (shared counters, median over vectors).
 */
export interface WorkPoint {
  digits: number;
  B: number;
  fb_size: number;
  polys: number;
  relations: number;
  partial_relations: number;
  combined_relations: number;
  deps_tried: number;
}

/**
 * Seven-counter agreement of one target over every raw repeat; timeouts stay separate from counter
 * mismatches.
 */
export interface WorkAgreement {
  lang: string;
  ok_runs: number;
  matched_runs: number;
  mismatched_runs: number;
  timeout_runs: number;
  other_fail_runs: number;
  mismatched_keys: string[];
}

export interface WorkSummary {
  digits: WorkPoint[];
  targets: WorkAgreement[];
}

/**
 * Metrics/sweep.json (core/sweep.py): warm batch sweep, same balanced semiprimes for every
 * language.
 */
export interface SweepDoc {
  schema_version: number;
  mode?: 'full';
  /**
   * Schema v2: repeated passes per vector and the machine the sweep ran on.
   */
  repeats?: number;
  repeat_order?: string[][];
  environment?: SweepEnvironment;
  id?: string;
  recorded_at?: string;
  git_commit?: string | null;
  /**
   * First seed (kept for older readers); see `seeds` for the full rotated list.
   */
  seed?: number;
  /**
   * Every seed of the run; vectors are drawn round-robin across them.
   */
  seeds?: number[];
  seed_mode?: string;
  timeout_s?: number;
  min_digits?: number;
  max_digits?: number;
  per_bucket?: number;
  tiers?: Tier[];
  /**
   * Language -> digit -> repeats run, where fewer than `repeats`.
   */
  reduced_repeats?: Record<string, Record<string, number>>;
  variant_pairs?: VariantPair[];
  work_summary?: WorkSummary;
  note?: string | null;
  machine?: Machine;
  languages: Record<string, SweepLang>;
}

export interface LangSummary {
  /**
   * Core/langs.json metadata (absent on runs recorded before multi-runtime targets).
   */
  family?: string;
  label?: string;
  runtime?: string | null;
  headline?: boolean;
  version: string | null;
  pass: number;
  xpass: number;
  xfail: number;
  fail: number;
  timeout: number;
  total: number;
  /**
   * Recorded timing totals; omitted from the UI bundle (views read per-vector timings).
   */
  wall_ms?: number;
  inner_ms?: number;
  vectors: VectorResult[];
}

export interface Machine {
  os: string;
  arch: string;
  cpu: string | null;
}

export interface Run {
  id: string;
  recorded_at: string;
  git_commit: string | null;
  git_subject: string | null;
  spec_version: number | null;
  /**
   * Recorded metadata below is omitted from the UI bundle; the full download keeps it.
   */
  tier?: string;
  note?: string | null;
  machine?: Machine;
  languages: Record<string, LangSummary>;
}

export interface MetricsDoc {
  schema_version: number;
  runs: Run[];
}

export const STATUSES: Status[] = ['PASS', 'XPASS', 'XFAIL', 'FAIL', 'TIMEOUT'];

// Colour per runtime target (src/runtimes.ts): fixed brand-based colour per variant.
export function langColors(langNames: string[]): Record<string, string> {
  const out: Record<string, string> = {};
  for (const name of langNames) out[name] = colorFor(langNames, name);
  return out;
}

export function langNames(run: Run | null): string[] {
  return run ? Object.keys(run.languages) : [];
}

export function shortCommit(sha: string | null): string {
  return sha ? sha.slice(0, 7) : '—';
}

export function fmtRatio(r: number): string {
  if (!Number.isFinite(r)) return '—';
  return (r >= 100 ? r.toFixed(0) : r >= 10 ? r.toFixed(1) : r.toFixed(2)) + '×';
}

/**
 * A duration in ms, rendered in the page's selected unit (ms / s, src/units.ts).
 */
export function fmtMs(ms: number | null | undefined): string {
  return fmtTime(ms);
}

export function fmtDate(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}
