// Types + decoder for the slim, columnar UI bundle (`qsp-ui-bundle.json`).
//
// The bundle is built from metrics/{runs,sweep,sweep-max}.json by `uiBundleEncode.ts` (run via
// web/scripts/build-data-bundles.mjs). It keeps only the fields the dashboard reads and stores each
// language's vectors as parallel arrays, with the shared test-vector metadata in a catalog. The
// decoder below rebuilds the exact `MetricsDoc` / `SweepDoc` shapes the views consume.
//
// This file is dependency-free (type-only imports) so Node can load it directly for the encoder
// round-trip test, and the browser bundle does not pull the encoder in.
import type { MetricsDoc, Run, SweepDoc } from '../metrics';
import type { MaxDoc } from './maxData.ts';

export const UI_BUNDLE_FORMAT = 'qsp-ui-bundle';
/**
 * Bump when the encoded layout changes; the client keys its localStorage entry on this.
 */
export const UI_BUNDLE_SCHEMA = 3;

/**
 * One value per row, `null` standing in for an absent entry (see `abs`).
 */
type Column = unknown[];

/**
 * Columnar vectors of one language (run or sweep).
 */
export interface EncRows {
  /**
   * Catalog index per row.
   */
  c: number[];
  status: string[];
  /**
   * Dense columns per vector field (omitted when the field is absent on every row).
   */
  [field: string]: Column;
}

export interface EncLang {
  /**
   * Language fields other than the vectors (family, label, runtime, version, pass, ...).
   */
  meta: Record<string, unknown>;
  rows: EncRows;
  /**
   * Per field: row indexes where the field is absent (as opposed to null).
   */
  abs?: Record<string, number[]>;
}

export interface EncRun {
  meta: Record<string, unknown>;
  languages: Record<string, EncLang>;
}

export interface EncSweep {
  meta: Record<string, unknown>;
  catalog: [string, number, string][];
  languages: Record<string, EncLang>;
  /**
   * Precomputed aggregates (see `VariantPair` / `WorkSummary` in metrics.ts), passed through as-is.
   */
  variant_pairs?: unknown[];
  work_summary?: unknown;
}

export interface UiBundle {
  format: typeof UI_BUNDLE_FORMAT;
  schema_version: number;
  /**
   * Canonical key order of `stage_ms` tuples.
   */
  stage_keys: string[];
  /**
   * Canonical key order of `counters` tuples (a shorter tuple means the trailing keys are absent).
   */
  counter_keys: string[];
  runs: {
    meta: Record<string, unknown>;
    /**
     * Shared test vectors: [id, n, digits, kind, tier, factors].
     */
    catalog: [string, string, number | null, string, string, string[] | null][];
    items: EncRun[];
  };
  sweep: EncSweep | null;
  sweep_max?: MaxDoc;
}

export interface DecodedBundle {
  doc: MetricsDoc;
  sweep: SweepDoc;
  maxSweep: MaxDoc | null;
}

/**
 * Fields of a run vector that live in columns (the rest comes from the catalog).
 */
export const RUN_FIELDS = ['inner_ms', 'wall_ms', 'error', 'stage_ms', 'counters'] as const;
/**
 * Fields of a sweep vector that live in columns (the rest comes from the catalog).
 */
export const SWEEP_FIELDS = [
  'error',
  'reason',
  'elapsed_ms',
  'wall_ms',
  'cpu_ms',
  'cpu_util',
  'peak_rss_mb',
  'stage_ms',
  'counters',
] as const;
/**
 * Fields stored sparsely as [[row, value], ...] (null everywhere else).
 */
export const SPARSE_FIELDS: readonly string[] = ['error', 'reason'];
/**
 * Fields stored as key-ordered tuples (see `stage_keys` / `counter_keys`).
 */
/**
 * Key order of a repeated-run statistic tuple (`Spread`): a shorter tuple means the trailing keys
 * are absent.
 */
export const STAT_KEYS = ['median', 'stdev', 'ci95_low', 'ci95_high', 'ci95_half', 'n'] as const;
/**
 * Per-bucket statistics stored in this order inside a bucket tuple: [digits, ...stats].
 */
export const BUCKET_STATS = ['elapsed_ms', 'wall_ms', 'cpu_ms', 'cpu_util', 'peak_rss_mb'] as const;
export const STAGE_FIELD = 'stage_ms';
export const COUNTER_FIELD = 'counters';

type Obj = Record<string, unknown>;

function fromTuple(keys: string[], t: unknown): unknown {
  if (!Array.isArray(t)) return t; // null or a raw object kept verbatim
  const o: Obj = {};
  for (let i = 0; i < t.length; i++) o[keys[i]] = t[i];
  return o;
}

function decodeLang(
  lang: EncLang,
  fields: readonly string[],
  rowMeta: (ci: number) => Obj,
  b: UiBundle,
): Obj[] {
  const { rows, abs } = lang;
  const absSets: Record<string, Set<number>> = {};
  for (const [f, idx] of Object.entries(abs ?? {})) absSets[f] = new Set(idx);
  const sparse: Record<string, Map<number, unknown>> = {};
  for (const f of SPARSE_FIELDS) if (rows[f]) sparse[f] = new Map(rows[f] as [number, unknown][]);
  const out: Obj[] = new Array(rows.c.length);
  for (let i = 0; i < rows.c.length; i++) {
    const v: Obj = rowMeta(rows.c[i]);
    v.status = rows.status[i];
    for (const f of fields) {
      const col = rows[f];
      if (!col || absSets[f]?.has(i)) continue;
      if (sparse[f]) v[f] = sparse[f].get(i) ?? null;
      else if (f === STAGE_FIELD) v[f] = fromTuple(b.stage_keys, col[i]);
      else if (f === COUNTER_FIELD) v[f] = fromTuple(b.counter_keys, col[i]);
      else v[f] = col[i];
    }
    out[i] = v;
  }
  return out;
}

function decodeBucket(t: unknown[]): Obj {
  const o: Obj = { digits: t[0] };
  BUCKET_STATS.forEach((k, i) => {
    const stat = t[i + 1];
    if (stat != null) o[k] = fromTuple(STAT_KEYS as unknown as string[], stat);
  });
  return o;
}

function decodeSweep(enc: EncSweep | null, b: UiBundle): SweepDoc {
  if (!enc) return { schema_version: 1, languages: {} };
  const languages: Obj = {};
  for (const [name, lang] of Object.entries(enc.languages)) {
    const vectors = decodeLang(
      lang,
      SWEEP_FIELDS,
      (ci) => {
        const [id, digits, n] = enc.catalog[ci];
        return { id, digits, n };
      },
      b,
    );
    const { buckets, ...meta } = lang.meta;
    languages[name] = {
      ...meta,
      vectors,
      ...(Array.isArray(buckets) ? { buckets: buckets.map(decodeBucket) } : {}),
    };
  }
  return {
    ...enc.meta,
    languages,
    ...(enc.variant_pairs ? { variant_pairs: enc.variant_pairs } : {}),
    ...(enc.work_summary ? { work_summary: enc.work_summary } : {}),
  } as unknown as SweepDoc;
}

/**
 * Rebuilds the `MetricsDoc` / `SweepDoc` shapes from a parsed `qsp-ui-bundle.json`. Throws when the
 * payload is not a bundle of the schema this build understands.
 */
export function decodeUiBundle(b: UiBundle): DecodedBundle {
  if (!b || b.format !== UI_BUNDLE_FORMAT || b.schema_version !== UI_BUNDLE_SCHEMA)
    throw new Error('Unsupported UI bundle (format/schema mismatch)');
  const runs: Run[] = b.runs.items.map((r) => {
    const languages: Obj = {};
    for (const [name, lang] of Object.entries(r.languages)) {
      const vectors = decodeLang(
        lang,
        RUN_FIELDS,
        (ci) => {
          const [id, n, digits, kind, tier, factors] = b.runs.catalog[ci];
          return { id, n, digits, kind, tier, factors };
        },
        b,
      );
      languages[name] = { ...lang.meta, vectors };
    }
    return { ...r.meta, languages } as unknown as Run;
  });
  return {
    doc: { ...b.runs.meta, runs } as unknown as MetricsDoc,
    sweep: decodeSweep(b.sweep, b),
    maxSweep: b.sweep_max ?? null,
  };
}
