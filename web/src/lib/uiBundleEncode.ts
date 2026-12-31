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
  'reduced_repeats',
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
  'reduced_repeats',
];

const RESOURCE_KEYS = ['rss_mb', 'minflt', 'majflt', 'nvcsw', 'nivcsw'];
const BOOTSTRAP_RESAMPLES = 800;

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
  const res = encodeResources((l.vectors ?? []) as Obj[]);
  if (res) out.resources = res;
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

function median(xs: number[]): number {
  const a = [...xs].sort((x, y) => x - y);
  const m = a.length >> 1;
  return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2;
}

/**
 * Six significant digits: keeps the aggregates lean without visible loss.
 */
function round6(x: number): number {
  return Number(x.toPrecision(6));
}

function isNum(x: unknown): x is number {
  return typeof x === 'number' && Number.isFinite(x);
}

/**
 * Deterministic PRNG (mulberry32) so the bootstrap CI is byte-identical on every build.
 */
function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function fnv1a(text: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 0x01000193) >>> 0;
  return h;
}

/**
 * Per-digit memory / fault / context-switch medians of one language (columnar), or null when the
 * vectors carry none of them.
 */
function encodeResources(vectors: Obj[]): Obj | null {
  const ok = vectors.filter((v) => v.status === 'ok');
  const digits = [...new Set(ok.map((v) => v.digits as number))].sort((a, b) => a - b);
  const out: Obj = { digits };
  let any = false;
  for (const k of RESOURCE_KEYS) {
    const col = digits.map((d) => {
      const xs = ok.filter((v) => v.digits === d && isNum(v[k])).map((v) => v[k] as number);
      return xs.length ? Number(median(xs).toFixed(3)) : null;
    });
    if (col.some((x) => x !== null)) {
      out[k] = col;
      any = true;
    }
  }
  return any ? out : null;
}

type Pair = { id: string; family: string; label: string; a: string; b: string };

/**
 * Version number embedded in a target key (go-1.27 -> 1.27), for ordering releases.
 */
function keyVersion(key: string): number[] {
  return (/(\d+(?:\.\d+)*)/.exec(key)?.[1] ?? '0').split('.').map(Number);
}

function cmpVersion(a: string, b: string): number {
  const x = keyVersion(a);
  const y = keyVersion(b);
  for (let i = 0; i < Math.max(x.length, y.length); i++)
    if ((x[i] ?? 0) !== (y[i] ?? 0)) return (x[i] ?? 0) - (y[i] ?? 0);
  return 0;
}

/**
 * Meaningful per-family pairs derived from the targets present (family / runtime / headline come
 * from core/langs.json via the sweep; a missing partner just drops the pair): `-native` / `-aot` /
 * `-pgo` builds against their plain build, the other C compilers, CPython versions and PyPy / NumPy
 * against the oldest CPython (or the headline), non-Node JavaScript runtimes against the headline,
 * and latest against earliest release for Go and Rust.
 */
export function deriveVariantPairs(langs: Record<string, Obj>): Pair[] {
  const keys = Object.keys(langs);
  const fam = (k: string) => (langs[k].family as string | undefined) ?? k.split('-')[0];
  const label = (k: string) => (langs[k].label as string | undefined) ?? k;
  const out: Pair[] = [];
  const seen = new Set<string>();
  function add(a: string, b: string) {
    if (a === b || !(a in langs) || !(b in langs)) return;
    const id = `${a}__vs__${b}`;
    if (seen.has(id)) return;
    seen.add(id);
    out.push({ id, family: fam(a), label: `${label(a)} vs ${label(b)}`, a, b });
  }
  for (const f of new Set(keys.map(fam))) {
    const ks = keys.filter((k) => fam(k) === f);
    const head = ks.find((k) => langs[k].headline === true) ?? ks[0];
    for (const k of ks) {
      const m = /^(.*)-(native|aot|pgo)$/.exec(k);
      if (m) add(k, m[1]);
    }
    const plain = ks.filter((k) => !/-(native|aot|pgo)$/.test(k)).sort(cmpVersion);
    const rt = (k: string) => (langs[k].runtime as string | null | undefined) ?? '';
    if (f === 'c') for (const k of plain) if (k !== head) add(k, head);
    if (f === 'python') {
      const cpy = plain.filter((k) => /^cpython-\d/.test(rt(k)));
      for (const k of cpy.slice(1)) add(k, cpy[0]);
      for (const k of plain.filter((k) => !cpy.includes(k))) add(k, head);
    }
    if (f === 'js')
      for (const k of plain) if (!rt(k).startsWith('node') && k !== head) add(k, head);
    if ((f === 'go' || f === 'rust') && plain.length >= 2) add(plain[plain.length - 1], plain[0]);
  }
  return out;
}

function vectorRepeatMedian(v: Obj): number | null {
  const reps = Array.isArray(v.repeats_elapsed_ms)
    ? (v.repeats_elapsed_ms as unknown[]).filter(isNum)
    : [];
  if (reps.length) return median(reps);
  return isNum(v.elapsed_ms) ? v.elapsed_ms : null;
}

/**
 * Per digit: median over vectors of median_repeats(a) / median_repeats(b) with a bootstrap 95% CI
 * over the vectors (repeats of one vector stay together), fixed-seed so the output is exact.
 */
function encodeVariantPairs(langs: Record<string, Obj>): Obj[] {
  return deriveVariantPairs(langs).map((p) => {
    const byId = new Map<string, Obj>();
    for (const v of (langs[p.b].vectors ?? []) as Obj[])
      if (v.status === 'ok') byId.set(v.id as string, v);
    const ratios = new Map<number, number[]>();
    for (const va of (langs[p.a].vectors ?? []) as Obj[]) {
      const vb = byId.get(va.id as string);
      if (va.status !== 'ok' || !vb) continue;
      const x = vectorRepeatMedian(va);
      const y = vectorRepeatMedian(vb);
      if (x === null || y === null || !(x > 0) || !(y > 0)) continue;
      const d = va.digits as number;
      if (!ratios.has(d)) ratios.set(d, []);
      ratios.get(d)!.push(x / y);
    }
    const points = [...ratios.entries()]
      .sort((u, w) => u[0] - w[0])
      .map(([digits, rs]) => {
        const med = median(rs);
        let lo = med;
        let hi = med;
        if (rs.length > 1) {
          const rnd = mulberry32(fnv1a(`${p.id}:${digits}`));
          const meds: number[] = [];
          for (let i = 0; i < BOOTSTRAP_RESAMPLES; i++) {
            const draw: number[] = [];
            for (let j = 0; j < rs.length; j++) draw.push(rs[Math.floor(rnd() * rs.length)]);
            meds.push(median(draw));
          }
          meds.sort((u, w) => u - w);
          lo = meds[Math.floor(0.025 * (meds.length - 1))];
          hi = meds[Math.ceil(0.975 * (meds.length - 1))];
        }
        return {
          digits,
          median: round6(med),
          ci95_low: round6(lo),
          ci95_high: round6(hi),
          n: rs.length,
        };
      });
    return { ...p, points };
  });
}

/**
 * Canonical counters per vector id: the most common 7-tuple across targets (first seen on ties).
 */
function canonicalCounters(langs: Record<string, Obj>): Map<string, { digits: number; c: Obj }> {
  const votes = new Map<string, { digits: number; tally: Map<string, { c: Obj; n: number }> }>();
  for (const l of Object.values(langs))
    for (const v of (l.vectors ?? []) as Obj[]) {
      const c = v.counters as Obj | null | undefined;
      if (v.status !== 'ok' || !c || typeof c !== 'object') continue;
      const e = votes.get(v.id as string) ?? { digits: v.digits as number, tally: new Map() };
      votes.set(v.id as string, e);
      const key = COUNTER_KEYS.map((k) => c[k]).join(',');
      const t = e.tally.get(key) ?? { c, n: 0 };
      t.n++;
      e.tally.set(key, t);
    }
  const out = new Map<string, { digits: number; c: Obj }>();
  for (const [id, e] of votes) {
    let best: { c: Obj; n: number } | null = null;
    for (const t of e.tally.values()) if (!best || t.n > best.n) best = t;
    if (best) out.set(id, { digits: e.digits, c: best.c });
  }
  return out;
}

/**
 * Algorithmic work per digit (median of the canonical counters over vectors) and each target's
 * seven-counter agreement over every raw repeat of the Full sweep. Timeouts and other failures are
 * counted apart from counter mismatches.
 */
function encodeWorkSummary(langs: Record<string, Obj>): Obj | null {
  const canon = canonicalCounters(langs);
  if (!canon.size) return null;
  const byDigits = new Map<number, Obj[]>();
  for (const { digits, c } of canon.values()) {
    if (!byDigits.has(digits)) byDigits.set(digits, []);
    byDigits.get(digits)!.push(c);
  }
  const order = [
    'B',
    'fb_size',
    'polys',
    'relations',
    'partial_relations',
    'combined_relations',
    'deps_tried',
  ];
  const digits = [...byDigits.entries()]
    .sort((a, b) => a[0] - b[0])
    .map(([d, cs]) => ({
      digits: d,
      ...Object.fromEntries(order.map((k) => [k, median(cs.map((c) => c[k]).filter(isNum))])),
    }));
  const targets = Object.entries(langs).map(([lang, l]) => {
    const reps = (l.repeats as Obj[] | undefined)?.filter((r) => Array.isArray(r.vectors));
    const passes: Obj[][] = reps?.length
      ? reps.map((r) => r.vectors as Obj[])
      : [(l.vectors ?? []) as Obj[]];
    const t = {
      lang,
      ok_runs: 0,
      matched_runs: 0,
      mismatched_runs: 0,
      timeout_runs: 0,
      other_fail_runs: 0,
    };
    const bad = new Set<string>();
    for (const pass of passes)
      for (const v of pass) {
        if (v.status === 'timeout') t.timeout_runs++;
        else if (v.status !== 'ok') t.other_fail_runs++;
        else {
          t.ok_runs++;
          const want = canon.get(v.id as string)?.c;
          const got = v.counters as Obj | null | undefined;
          const diff = !want
            ? []
            : !got || typeof got !== 'object'
              ? ['counters']
              : COUNTER_KEYS.filter((k) => got[k] !== want[k]);
          if (diff.length) {
            t.mismatched_runs++;
            for (const k of diff) bad.add(k);
          } else t.matched_runs++;
        }
      }
    return { ...t, mismatched_keys: [...COUNTER_KEYS, 'counters'].filter((k) => bad.has(k)) };
  });
  return { digits, targets };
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
  const all = (doc.languages ?? {}) as Record<string, Obj>;
  const work = encodeWorkSummary(all);
  const pairs = encodeVariantPairs(all);
  return {
    meta: pick(doc, SWEEP_META_KEYS),
    catalog: catalog.rows,
    languages,
    ...(pairs.length ? { variant_pairs: pairs } : {}),
    ...(work ? { work_summary: work } : {}),
  };
}

function omit(o: Obj, keys: string[]): Obj {
  return Object.fromEntries(Object.entries(o).filter(([k]) => !keys.includes(k)));
}

/**
 * Builds the slim UI bundle from the parsed runs / sweep documents. Only the latest run (the last
 * recorded one) is compiled in; the full download keeps every run.
 */
export function encodeUiBundle(runsDoc: Obj, sweepDoc: Obj | null): UiBundle {
  const catalog = internTable<UiBundle['runs']['catalog'][number]>();
  const { runs, ...runsMeta } = runsDoc as { runs: Obj[] } & Obj;
  const items: EncRun[] = (runs ?? []).slice(-1).map((r) => {
    const { languages, ...allMeta } = r as { languages: Record<string, Obj> } & Obj;
    const meta = omit(allMeta, ['tier', 'note', 'machine']);
    const encLangs: Record<string, EncLang> = {};
    for (const [name, l] of Object.entries(languages ?? {})) {
      const { vectors, ...allLangMeta } = l as { vectors: Obj[] } & Obj;
      const lmeta = omit(allLangMeta, ['wall_ms', 'inner_ms']);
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
