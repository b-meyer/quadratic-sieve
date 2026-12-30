// Encoder for the slim columnar UI bundle (`qsp-ui-bundle.json`); the decoder lives in uiBundle.ts.
// Node-only (used by web/scripts/build-data-bundles.mjs and the Vite plugin), so it is kept out of
// the browser bundle. Output is deterministic: same metrics in, byte-identical JSON out.
import {
  BUCKET_STATS,
  COUNTER_FIELD,
  RUN_FIELDS,
  SPARSE_FIELDS,
  STAGE_FIELD,
  STAT_KEYS,
  SWEEP_FIELDS,
  UI_BUNDLE_FORMAT,
  UI_BUNDLE_SCHEMA,
} from './uiBundle.ts';
import type { EncLang, EncRows, EncRun, EncSweep, UiBundle } from './uiBundle.ts';

type Obj = Record<string, unknown>;

const STAGE_KEYS = ['guards', 'factor_base', 'sieve', 'gf2', 'extract'];
const COUNTER_KEYS = [
  'B',
  'fb_size',
  'relations',
  'deps_tried',
  'partial_relations',
  'combined_relations',
  'polys',
];

/**
 * Sweep-file fields the dashboard reads (everything else, e.g. seeds/warmup/balance, is dropped).
 */
const SWEEP_META_KEYS = [
  'schema_version',
  'mode',
  'id',
  'recorded_at',
  'git_commit',
  'spec_version',
  'note',
  'machine',
  'anchor_digits',
  'tiers',
  'timeout_s',
  'min_digits',
  'max_digits',
  'repeats',
  'repeat_order',
  'environment',
];
/**
 * Sweep language fields the dashboard reads (buckets are recomputed from the vectors).
 */
const SWEEP_LANG_KEYS = [
  'family',
  'label',
  'runtime',
  'headline',
  'version',
  'max_digits_solved',
  'cutoff_digits',
];

const RUSAGE_STATS = ['cpu_ms', 'cpu_util', 'peak_rss_mb', 'wall_ms'];

const RUN_VECTOR_KEYS = new Set([
  'id',
  'n',
  'digits',
  'kind',
  'tier',
  'factors',
  'status',
  ...RUN_FIELDS,
]);

/**
 * A key-ordered tuple when the object's keys are a prefix of the canonical order (any order);
 * otherwise the raw object, so nothing is ever lost.
 */
function toTuple(keys: string[], v: unknown): unknown {
  if (v === null || typeof v !== 'object' || Array.isArray(v)) return v;
  const o = v as Obj;
  const n = Object.keys(o).length;
  if (n > keys.length || !keys.slice(0, n).every((k) => k in o)) return o;
  return keys.slice(0, n).map((k) => o[k]);
}

function pick(src: Obj, keys: readonly string[]): Obj {
  const out: Obj = {};
  for (const k of keys) if (k in src) out[k] = src[k];
  return out;
}

/**
 * A repeated-run statistic as a key-ordered tuple (null when absent).
 */
function statTuple(v: unknown): unknown {
  return v && typeof v === 'object' ? toTuple([...STAT_KEYS], pick(v as Obj, STAT_KEYS)) : null;
}

function hasCi(b: Obj): boolean {
  return BUCKET_STATS.some((k) => (b[k] as Obj | undefined)?.ci95_low !== undefined);
}

/**
 * Schema v2 language extras: per-bucket CI/CPU/memory statistics and whole-sweep rusage.
 */
function encodeLangExtras(l: Obj): Obj {
  const out: Obj = {};
  // v1 buckets (median/mean/min/max only) are recomputed from the vectors, so only CI buckets travel.
  if (Array.isArray(l.buckets) && (l.buckets as Obj[]).some((b) => hasCi(b)))
    out.buckets = (l.buckets as Obj[]).map((b) => [
      b.digits,
      ...BUCKET_STATS.map((k) => statTuple(b[k])),
    ]);
  const r = l.rusage as Obj | undefined;
  if (r && typeof r === 'object') {
    const ru: Obj = pick(r, ['repeats']);
    for (const k of RUSAGE_STATS)
      if (r[k] && typeof r[k] === 'object') ru[k] = pick(r[k] as Obj, STAT_KEYS);
    out.rusage = ru;
  }
  return out;
}

function internTable<T>(): { index(row: T): number; rows: T[] } {
  const map = new Map<string, number>();
  const rows: T[] = [];
  return {
    rows,
    index(row) {
      const key = JSON.stringify(row);
      let i = map.get(key);
      if (i === undefined) {
        i = rows.length;
        rows.push(row);
        map.set(key, i);
      }
      return i;
    },
  };
}

function encodeRows(
  vectors: Obj[],
  fields: readonly string[],
  catalogIndex: (v: Obj) => number,
): Pick<EncLang, 'rows' | 'abs'> {
  const rows: Obj = { c: vectors.map(catalogIndex), status: vectors.map((v) => v.status) };
  const abs: Record<string, number[]> = {};
  for (const f of fields) {
    const sparse = SPARSE_FIELDS.includes(f);
    const present = vectors.some((v) => f in v);
    if (!present) continue;
    const dense: unknown[] = [];
    const sp: [number, unknown][] = [];
    vectors.forEach((v, i) => {
      if (!(f in v)) {
        (abs[f] ??= []).push(i);
        dense.push(null);
        return;
      }
      const val = v[f];
      if (sparse) {
        if (val !== null) sp.push([i, val]);
      } else if (f === STAGE_FIELD) dense.push(toTuple(STAGE_KEYS, val));
      else if (f === COUNTER_FIELD) dense.push(toTuple(COUNTER_KEYS, val));
      else dense.push(val);
    });
    rows[f] = sparse ? sp : dense;
  }
  return { rows: rows as unknown as EncRows, ...(Object.keys(abs).length ? { abs } : {}) };
}

function encodeSweep(doc: Obj | null | undefined): EncSweep | null {
  if (!doc) return null;
  const catalog = internTable<[string, number, string]>();
  const languages: Record<string, EncLang> = {};
  for (const [name, l] of Object.entries((doc.languages ?? {}) as Record<string, Obj>)) {
    const vectors = (l.vectors ?? []) as Obj[];
    languages[name] = {
      meta: { ...pick(l, SWEEP_LANG_KEYS), ...encodeLangExtras(l) },
      ...encodeRows(vectors, SWEEP_FIELDS, (v) =>
        catalog.index([v.id as string, v.digits as number, v.n as string]),
      ),
    };
  }
  return { meta: pick(doc, SWEEP_META_KEYS), catalog: catalog.rows, languages };
}

/**
 * Builds the slim UI bundle from the parsed runs / sweep documents.
 */
export function encodeUiBundle(runsDoc: Obj, sweepDoc: Obj | null): UiBundle {
  const catalog = internTable<UiBundle['runs']['catalog'][number]>();
  const { runs, ...runsMeta } = runsDoc as { runs: Obj[] } & Obj;
  const items: EncRun[] = (runs ?? []).map((r) => {
    const { languages, ...meta } = r as { languages: Record<string, Obj> } & Obj;
    const encLangs: Record<string, EncLang> = {};
    for (const [name, l] of Object.entries(languages ?? {})) {
      const { vectors, ...lmeta } = l as { vectors: Obj[] } & Obj;
      for (const v of vectors) {
        const extra = Object.keys(v).filter((k) => !RUN_VECTOR_KEYS.has(k));
        if (extra.length)
          throw new Error(
            `run ${String(r.id)} ${name}: unsupported vector field(s) ${extra.join(', ')}`,
          );
      }
      encLangs[name] = {
        meta: lmeta,
        ...encodeRows(vectors, RUN_FIELDS, (v) =>
          catalog.index([
            v.id as string,
            v.n as string,
            v.digits as number | null,
            v.kind as string,
            v.tier as string,
            v.factors as string[] | null,
          ]),
        ),
      };
    }
    return { meta, languages: encLangs };
  });
  return {
    format: UI_BUNDLE_FORMAT,
    schema_version: UI_BUNDLE_SCHEMA,
    stage_keys: STAGE_KEYS,
    counter_keys: COUNTER_KEYS,
    runs: { meta: runsMeta, catalog: catalog.rows, items },
    sweep: encodeSweep(sweepDoc),
  };
}

/**
 * The full download: every metrics file intact in one document.
 */
export function buildFullDataset(parts: {
  runs: unknown;
  sweep: unknown;
  sweep_max?: unknown;
  traces: unknown;
  changelog: unknown;
}): Record<string, unknown> {
  return {
    schema_version: 1,
    runs: parts.runs,
    sweep: parts.sweep,
    ...('sweep_max' in parts ? { sweep_max: parts.sweep_max } : {}),
    traces: parts.traces,
    changelog: parts.changelog,
  };
}
