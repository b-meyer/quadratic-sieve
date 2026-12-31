// Lossless compact Full sweep storage (metrics/sweep.json schema_version 3) -> schema v2 expansion.
// Mirror of core/sweep_schema.py: the aggregates (per-language vectors/buckets, per-repeat buckets) are
// recomputed from the raw per-repeat records with the same arithmetic as core/sweep.py, and counters /
// digits / seed / "error": null dropped from raw records are restored. v1 / v2 documents pass through.
// Node-only (web data build), so it is kept out of the browser bundle.

type Obj = Record<string, any>;

export const COMPACT_SCHEMA_VERSION = 3;
const EXPANDED_SCHEMA_VERSION = 2;
const STAGES = ['guards', 'factor_base', 'sieve', 'gf2', 'extract'];
const COUNTERS = [
  'B',
  'fb_size',
  'relations',
  'deps_tried',
  'partial_relations',
  'combined_relations',
  'polys',
];
const VECTOR_FIELDS = ['digits', 'seed'];

export function isCompactSweep(doc: unknown): boolean {
  const d = doc as Obj | null;
  return (
    !!d &&
    typeof d === 'object' &&
    d.schema_version === COMPACT_SCHEMA_VERSION &&
    (d.mode ?? 'full') === 'full'
  );
}

// --- Python-compatible arithmetic ---------------------------------------------------------------

const f64 = new Float64Array(1);
const u32 = new Uint32Array(f64.buffer);

/**
 * Exact value of a finite double as [numerator, denominator] with denominator a power of two.
 */
function exactRatio(x: number): [bigint, bigint] {
  f64[0] = x;
  const lo = BigInt(u32[0]);
  const hi = BigInt(u32[1]);
  const negative = hi >> 31n === 1n;
  const exp = Number((hi >> 20n) & 0x7ffn);
  let mant = ((hi & 0xfffffn) << 32n) | lo;
  let e: number;
  if (exp === 0) {
    e = -1074;
  } else {
    mant |= 1n << 52n;
    e = exp - 1075;
  }
  if (negative) mant = -mant;
  return e >= 0 ? [mant << BigInt(e), 1n] : [mant, 1n << BigInt(-e)];
}

function floorDiv(a: bigint, b: bigint): bigint {
  let q = a / b;
  if (a % b !== 0n && a < 0n !== b < 0n) q -= 1n;
  return q;
}

function isqrtBig(n: bigint): bigint {
  if (n < 2n) return n;
  let x = 1n << BigInt(Math.ceil(n.toString(2).length / 2));
  for (;;) {
    const y = (x + n / x) >> 1n;
    if (y >= x) return x;
    x = y;
  }
}

/**
 * Statistics._integer_sqrt_of_frac_rto(n, m): sqrt(n / m) nearest integer, round-to-odd.
 */
function isqrtFracRto(n: bigint, m: bigint): bigint {
  const a = isqrtBig(n / m);
  return a * a * m !== n ? a | 1n : a;
}

/**
 * Square root of n/m as a double, exact to the last bit (statistics._float_sqrt_of_frac).
 */
function floatSqrtOfFrac(n: bigint, m: bigint): number {
  const sqrtBitWidth = 2 * 53 + 3;
  const bitLen = (x: bigint) => (x === 0n ? 0 : x.toString(2).length);
  const q = Math.floor((bitLen(n) - bitLen(m) - sqrtBitWidth) / 2);
  let numerator: bigint;
  let denominator: bigint;
  if (q >= 0) {
    numerator = isqrtFracRto(n, m << BigInt(2 * q)) << BigInt(q);
    denominator = 1n;
  } else {
    numerator = isqrtFracRto(n << BigInt(-2 * q), m);
    denominator = 1n << BigInt(-q);
  }
  return ratioToDouble(numerator, denominator);
}

/**
 * Numerator/denominator (denominator > 0) exact to the last bit to double, round-half-even.
 */
function ratioToDouble(num: bigint, den: bigint): number {
  if (num === 0n) return 0;
  const neg = num < 0n;
  const a = neg ? -num : num;
  // find exponent so that quotient has 53 bits
  let e = a.toString(2).length - den.toString(2).length - 53;
  const scaled = (k: number): [bigint, bigint] =>
    k >= 0 ? [a, den << BigInt(k)] : [a << BigInt(-k), den];
  // adjust e so that a / (den * 2^e) is in [2^52, 2^53)
  for (;;) {
    const [p, q] = scaled(e);
    const fl = p / q;
    if (fl < 1n << 52n) {
      e -= 1;
      continue;
    }
    if (fl >= 1n << 53n) {
      e += 1;
      continue;
    }
    break;
  }
  const [p, q] = scaled(e);
  let m = p / q;
  const r = p % q;
  const twice = 2n * r;
  if (twice > q || (twice === q && m % 2n === 1n)) m += 1n;
  let result = Number(m) * Math.pow(2, e);
  if (!Number.isFinite(result)) result = Infinity;
  return neg ? -result : result;
}

/**
 * Python round(x, ndigits) for a finite float: exact to the last bit decimal, ties to even.
 */
export function pyRound(x: number, ndigits: number): number {
  if (!Number.isFinite(x) || x === 0) return x;
  const [n0, d0] = exactRatio(x);
  const p10 = 10n ** BigInt(ndigits);
  // value * 10^ndigits = n0 * p10 / d0
  const num = n0 * p10;
  let q = floorDiv(num, d0);
  const r = num - q * d0;
  const twice = 2n * (r < 0n ? -r : r);
  if (twice > d0 || (twice === d0 && q % 2n !== 0n)) q += 1n;
  // q / 10^ndigits as double
  return ratioToDouble(q, p10);
}

/**
 * Math.fsum: exact summation of finite doubles, exact to the last bit.
 */
export function pyFsum(values: number[]): number {
  let sum = 0n;
  let den = 1n;
  const ratios = values.map((v) => exactRatio(v));
  for (const [, d] of ratios) if (d > den) den = d;
  for (const [n, d] of ratios) sum += n * (den / d);
  return ratioToDouble(sum, den);
}

function pyFmean(values: number[]): number {
  return pyFsum(values) / values.length;
}

function sortedNums(values: number[]): number[] {
  return [...values].sort((a, b) => a - b);
}

export function pyMedian(values: number[]): number {
  const data = sortedNums(values);
  const n = data.length;
  if (n % 2 === 1) return data[n >> 1];
  const i = n >> 1;
  return (data[i - 1] + data[i]) / 2;
}

/**
 * Statistics.stdev: exact sample standard deviation, exact to the last bit.
 */
export function pyStdev(values: number[]): number {
  const n = values.length;
  const ratios = values.map((v) => exactRatio(v));
  let sxN = 0n;
  let sxD = 1n;
  // exact sums via common denominator
  let den = 1n;
  for (const [, d] of ratios) if (d > den) den = d;
  let sx = 0n;
  let sxx = 0n;
  // sxx denominators are d^2; use den^2
  for (const [num, d] of ratios) {
    sx += num * (den / d);
    const dd = d * d;
    sxx += num * num * ((den * den) / dd);
  }
  const N = BigInt(n);
  // ssd = (count * sxx - sx^2) / count, with sx over den and sxx over den^2
  const ssdN = N * sxx - sx * sx;
  const ssdD = den * den * N;
  // mss = ssd / (n - 1)
  const mssN = ssdN;
  const mssD = ssdD * (N - 1n);
  void sxN;
  void sxD;
  if (mssN === 0n) return 0;
  return floatSqrtOfFrac(mssN, mssD);
}

const T_CRIT_95: Record<number, number> = {
  1: 12.7062,
  2: 4.3027,
  3: 3.1824,
  4: 2.7764,
  5: 2.5706,
  6: 2.4469,
  7: 2.3646,
  8: 2.306,
  9: 2.2622,
  10: 2.2281,
  11: 2.201,
  12: 2.1788,
  13: 2.1604,
  14: 2.1448,
  15: 2.1314,
  16: 2.1199,
  17: 2.1098,
  18: 2.1009,
  19: 2.093,
  20: 2.086,
  21: 2.0796,
  22: 2.0739,
  23: 2.0687,
  24: 2.0639,
  25: 2.0595,
  26: 2.0555,
  27: 2.0518,
  28: 2.0484,
  29: 2.0452,
  30: 2.0423,
};

function tCrit95(df: number): number {
  if (df <= 0) return 0;
  if (df in T_CRIT_95) return T_CRIT_95[df];
  return 1.959964 + 2.372 / df + 2.822 / (df * df);
}

function spread(values: number[], includeCi = true): Obj {
  const n = values.length;
  const mean = pyFmean(values);
  const med = pyMedian(values);
  const out: Obj = {
    n,
    median: pyRound(med, 6),
    mean: pyRound(mean, 6),
    min: pyRound(Math.min(...values), 6),
    max: pyRound(Math.max(...values), 6),
  };
  if (n >= 2) {
    const sd = pyStdev(values);
    out.stdev = pyRound(sd, 6);
    if (includeCi) {
      const half = (tCrit95(n - 1) * sd) / Math.sqrt(n);
      out.ci95_low = pyRound(mean - half, 6);
      out.ci95_high = pyRound(mean + half, 6);
      out.ci95_half = pyRound(half, 6);
    }
  }
  return out;
}

function tierOf(tiers: Obj[], d: number): Obj {
  for (const t of tiers) if (t.from <= d && d <= t.to) return t;
  return tiers[tiers.length - 1];
}

function trimRows(okRows: Obj[], trim: number): Obj[] {
  if (trim > 0 && okRows.length > 2 * trim) {
    const s = [...okRows].sort((a, b) => a.elapsed_ms - b.elapsed_ms);
    return s.slice(trim, -trim);
  }
  return okRows;
}

const has = (o: Obj, k: string) => o[k] !== undefined && o[k] !== null;
const count = (rows: Obj[], status: string) => rows.filter((r) => r.status === status).length;

function bucketStatus(rows: Obj[], ok: Obj[], skipped: number, timeouts: number): string {
  return ok.length === rows.length
    ? 'ok'
    : skipped === rows.length
      ? 'skipped'
      : timeouts
        ? 'timeout'
        : 'partial';
}

function groupByDigits(rows: Obj[]): Map<number, Obj[]> {
  const m = new Map<number, Obj[]>();
  for (const r of rows) {
    const list = m.get(r.digits);
    if (list) list.push(r);
    else m.set(r.digits, [r]);
  }
  return m;
}

function stageSums(b: Obj, kept: Obj[], divisor: number): void {
  if (kept.every((r) => r.stage_ms)) {
    const sum: Obj = {};
    const med: Obj = {};
    for (const s of STAGES) {
      let acc = 0;
      for (const r of kept) acc += r.stage_ms[s];
      sum[s] = pyRound(acc / divisor, 6);
      med[s] = pyRound(pyMedian(kept.map((r) => r.stage_ms[s])), 6);
    }
    b.stage_ms_sum = sum;
    b.stage_ms_median = med;
  }
  const present = COUNTERS.filter((c) => kept.every((r) => r.counters && c in r.counters));
  if (present.length) {
    const cm: Obj = {};
    for (const c of present) cm[c] = pyMedian(kept.map((r) => r.counters[c]));
    b.counters_median = cm;
  }
}

function spreadFields(b: Obj, kept: Obj[], includeCi: boolean): void {
  b.elapsed_ms = spread(
    kept.map((r) => r.elapsed_ms),
    includeCi,
  );
  b.wall_ms = spread(
    kept.filter((r) => has(r, 'wall_ms')).map((r) => r.wall_ms),
    includeCi,
  );
  for (const field of [
    'cpu_ms',
    'user_cpu_ms',
    'sys_cpu_ms',
    'cpu_util',
    'peak_rss_mb',
    'rss_mb',
  ]) {
    const vals = kept.filter((r) => has(r, field)).map((r) => r[field]);
    if (vals.length) b[field] = spread(vals, includeCi);
  }
}

/**
 * Core/sweep.py aggregate(): per-digit buckets of one repeat.
 */
export function aggregate(results: Obj[], tiers: Obj[]): Obj[] {
  const byD = groupByDigits(results);
  const buckets: Obj[] = [];
  for (const d of [...byD.keys()].sort((a, b) => a - b)) {
    const rows = byD.get(d)!;
    const ok = rows.filter((r) => r.status === 'ok');
    const skipped = count(rows, 'skipped');
    const timeouts = count(rows, 'timeout');
    const kept = trimRows(ok, tierOf(tiers, d).trim);
    const b: Obj = {
      digits: d,
      total: rows.length,
      solved: ok.length,
      kept: kept.length,
      trimmed: ok.length - kept.length,
      timeouts,
      crashes: count(rows, 'crash'),
      failed: count(rows, 'failed'),
      skipped,
      status: bucketStatus(rows, ok, skipped, timeouts),
    };
    if (kept.length) {
      spreadFields(b, kept, true);
      stageSums(b, kept, 1);
    }
    buckets.push(b);
  }
  return buckets;
}

/**
 * Core/sweep.py aggregate_across_repeats().
 */
export function aggregateAcrossRepeats(
  repeatRuns: Obj[],
  tiers: Obj[],
  plannedRepeats: number | null,
): Obj[] {
  const byDKept = new Map<number, Obj[]>();
  const byDAll = new Map<number, Obj[]>();
  const byDRepeats = new Map<number, number>();
  for (const run of repeatRuns) {
    const perD = groupByDigits(run.vectors);
    for (const r of run.vectors as Obj[]) {
      const list = byDAll.get(r.digits);
      if (list) list.push(r);
      else byDAll.set(r.digits, [r]);
    }
    for (const [d, rows] of perD) {
      byDRepeats.set(d, (byDRepeats.get(d) ?? 0) + 1);
      const ok = rows.filter((r) => r.status === 'ok');
      const kept = byDKept.get(d) ?? [];
      kept.push(...trimRows(ok, tierOf(tiers, d).trim));
      byDKept.set(d, kept);
    }
  }
  const expected = plannedRepeats ?? repeatRuns.length;
  const buckets: Obj[] = [];
  for (const d of [...byDAll.keys()].sort((a, b) => a - b)) {
    const rows = byDAll.get(d)!;
    const ok = rows.filter((r) => r.status === 'ok');
    const kept = byDKept.get(d) ?? [];
    const bucketRepeats = byDRepeats.get(d)!;
    const isReduced = bucketRepeats < expected;
    const includeCi = bucketRepeats >= 2;
    const skipped = count(rows, 'skipped');
    const timeouts = count(rows, 'timeout');
    const b: Obj = {
      digits: d,
      total: rows.length,
      solved: ok.length,
      kept: kept.length,
      trimmed: ok.length - kept.length,
      repeats: bucketRepeats,
      timeouts,
      crashes: count(rows, 'crash'),
      failed: count(rows, 'failed'),
      skipped,
      status: bucketStatus(rows, ok, skipped, timeouts),
    };
    if (isReduced) b.reduced_repeats = true;
    if (kept.length) {
      spreadFields(b, kept, includeCi);
      stageSums(b, kept, bucketRepeats);
    }
    buckets.push(b);
  }
  return buckets;
}

/**
 * Python int(round(x)): nearest integer, ties to even.
 */
function pyRoundInt(x: number): number {
  return pyRound(x, 0);
}

/**
 * Core/sweep.py combine_repeats(): aggregated per-vector records of one target.
 */
export function combineVectors(repeatRuns: Obj[], vectors: Obj[]): Obj[] {
  const byId = new Map<string, Obj[]>();
  for (const run of repeatRuns) {
    for (const row of run.vectors as Obj[]) {
      const list = byId.get(row.id);
      if (list) list.push(row);
      else byId.set(row.id, [row]);
    }
  }
  const out: Obj[] = [];
  for (const vec of vectors) {
    const vid = vec.id;
    const rows = byId.get(vid) ?? [];
    const ok = rows.filter((r) => r.status === 'ok');
    const o: Obj = { id: vid, digits: vec.digits, seed: vec.seed ?? null, n: vec.n };
    if (ok.length && ok.length > rows.length / 2) {
      o.status = 'ok';
      o.error = null;
      o.elapsed_ms = pyRound(pyMedian(ok.map((r) => r.elapsed_ms)), 6);
      o.wall_ms = pyRound(pyMedian(ok.filter((r) => has(r, 'wall_ms')).map((r) => r.wall_ms)), 6);
      o.repeats_elapsed_ms = ok.map((r) => r.elapsed_ms);
      for (const field of [
        'user_cpu_ms',
        'sys_cpu_ms',
        'cpu_ms',
        'cpu_util',
        'rss_mb',
        'peak_rss_mb',
      ]) {
        const vals = ok.filter((r) => has(r, field)).map((r) => r[field]);
        if (vals.length) o[field] = pyRound(pyMedian(vals), field === 'cpu_util' ? 4 : 3);
      }
      const cpuVals = ok.filter((r) => has(r, 'cpu_ms')).map((r) => r.cpu_ms);
      if (cpuVals.length) o.repeats_cpu_ms = cpuVals;
      const rssVals = ok.filter((r) => has(r, 'peak_rss_mb')).map((r) => r.peak_rss_mb);
      if (rssVals.length) o.repeats_peak_rss_mb = rssVals;
      for (const field of ['minflt', 'majflt', 'nvcsw', 'nivcsw']) {
        const vals = ok.filter((r) => has(r, field)).map((r) => r[field]);
        if (vals.length) o[field] = pyRoundInt(pyMedian(vals));
      }
      if (ok.every((r) => r.stage_ms)) {
        const st: Obj = {};
        for (const s of STAGES) st[s] = pyRound(pyMedian(ok.map((r) => r.stage_ms[s])), 6);
        o.stage_ms = st;
      }
      if (ok.every((r) => r.counters)) {
        const keys = Object.keys(ok[0].counters);
        const c: Obj = {};
        for (const k of keys)
          if (ok.every((r) => k in r.counters))
            c[k] = pyRoundInt(pyMedian(ok.map((r) => r.counters[k])));
        o.counters = c;
      }
    } else {
      const nonOk = rows.filter((r) => r.status !== 'ok');
      const first = nonOk.length ? nonOk[0] : rows.length ? rows[0] : { status: 'skipped' };
      o.status = first.status ?? 'skipped';
      if (first.reason) o.reason = first.reason;
      if (first.error) o.error = first.error;
      const wallVals = rows.filter((r) => has(r, 'wall_ms')).map((r) => r.wall_ms);
      if (wallVals.length) o.wall_ms = pyRound(pyMedian(wallVals), 1);
    }
    out.push(o);
  }
  return out;
}

// --- expansion ----------------------------------------------------------------------------------

function expandRow(
  row: Obj,
  top: Map<string, Obj>,
  counters: Map<string, Obj>,
  order: string[] | undefined,
): Obj {
  const tv = top.get(row.id);
  const out: Obj = {};
  for (const [k, v] of Object.entries(row)) {
    out[k] = v;
    if (k === 'status' && v === 'ok' && !('error' in row)) out.error = null;
    if (k === 'id' && tv) {
      for (const f of VECTOR_FIELDS) if (!(f in row) && f in tv) out[f] = tv[f];
    }
  }
  if (!('counters' in row) && row.status === 'ok' && counters.has(row.id)) {
    const c = counters.get(row.id)!;
    if (order && order.length) {
      const re: Obj = {};
      for (const k of order) if (k in c) re[k] = c[k];
      for (const k of Object.keys(c)) if (!(k in re)) re[k] = c[k];
      out.counters = re;
    } else out.counters = { ...c };
  }
  return out;
}

/**
 * Expands a schema v3 Full sweep document to the schema v2 shape. Other documents are returned
 * unchanged.
 */
export function expandSweep<T>(doc: T): T {
  if (!isCompactSweep(doc)) return doc;
  const src = doc as Obj;
  const out: Obj = { ...src };
  out.schema_version = EXPANDED_SCHEMA_VERSION;
  const topCompact: Obj[] = src.vectors ?? [];
  const counters = new Map<string, Obj>();
  for (const v of topCompact)
    if (v.counters !== undefined && v.counters !== null) counters.set(v.id, v.counters);
  const top: Obj[] = topCompact.map((v) => {
    const t: Obj = {};
    for (const [k, val] of Object.entries(v)) if (k !== 'counters') t[k] = val;
    return t;
  });
  out.vectors = top;
  const topById = new Map(top.map((v) => [v.id, v]));
  const tiers: Obj[] = src.tiers ?? [];
  const planned: number | null = src.repeats ?? null;
  const languages: Obj = {};
  for (const [name, entry] of Object.entries<Obj>(src.languages ?? {})) {
    const order: string[] | undefined = entry.counters_key_order;
    const runs: Obj[] = [];
    for (const run of entry.repeats ?? []) {
      const rows = (run.vectors ?? []).map((r: Obj) => expandRow(r, topById, counters, order));
      const nr: Obj = {};
      for (const [k, v] of Object.entries(run)) {
        nr[k] = k === 'vectors' ? rows : v;
        if (k === 'vectors') nr.buckets = aggregate(rows, tiers);
      }
      runs.push(nr);
    }
    const ne: Obj = {};
    let inserted = false;
    for (const [k, v] of Object.entries(entry)) {
      if (k === 'repeats') {
        ne.vectors = combineVectors(runs, top);
        ne.buckets = aggregateAcrossRepeats(runs, tiers, planned);
        ne.repeats = runs;
        inserted = true;
      } else if (k !== 'counters_key_order') ne[k] = v;
    }
    if (!inserted && runs.length) {
      ne.vectors = combineVectors(runs, top);
      ne.buckets = aggregateAcrossRepeats(runs, tiers, planned);
    }
    languages[name] = ne;
  }
  out.languages = languages;
  return out as T;
}
