// Round-trip test: builds the slim UI bundle from the real metrics/*.json, decodes it with the
// browser decoder, and checks every field the dashboard reads against the originals.
// Usage: node scripts/test-ui-bundle.mjs
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { brotliCompressSync, gzipSync } from 'node:zlib';
import { expandSweep, isCompactSweep } from '../src/lib/sweepSchema.ts';
import { decodeUiBundle } from '../src/lib/uiBundle.ts';
import { buildBundles, readMetrics, renderBundles } from './data-bundles.ts';

const metrics = join(dirname(fileURLToPath(import.meta.url)), '..', '..', 'metrics');
const read = (n) => JSON.parse(readFileSync(join(metrics, `${n}.json`), 'utf8'));
const raw = {
  runs: read('runs'),
  // metrics/sweep.json may be stored compact (schema v3); compare against its schema v2 expansion.
  sweep: expandSweep(read('sweep')),
  traces: read('traces'),
  changelog: read('changelog'),
};

const { ui, full } = buildBundles(metrics);
assert.equal(buildBundles(metrics).ui, ui, 'ui bundle is deterministic');
assert.equal(buildBundles(metrics).full, full, 'full dataset is deterministic');

// Over the wire: parse the text exactly as the client does.
const decoded = decodeUiBundle(JSON.parse(ui));

/**
 * Picks the listed keys that exist on `o` (absent stays absent).
 */
const pick = (o, keys) => Object.fromEntries(keys.filter((k) => k in o).map((k) => [k, o[k]]));

// Runs: nothing is dropped, so the decoded doc must equal the original exactly (key order aside).
assert.deepStrictEqual(decoded.doc, raw.runs, 'runs.json round-trips exactly');
assert.equal(decoded.doc.runs.length, raw.runs.runs.length);
assert.deepEqual(
  decoded.doc.runs.map((r) => r.id),
  raw.runs.runs.map((r) => r.id),
  'run ids/order',
);
let vectors = 0;
for (const [i, run] of raw.runs.runs.entries()) {
  assert.deepEqual(Object.keys(decoded.doc.runs[i].languages), Object.keys(run.languages));
  for (const [lang, l] of Object.entries(run.languages)) {
    const d = decoded.doc.runs[i].languages[lang];
    assert.equal(d.vectors.length, l.vectors.length);
    for (const [j, v] of l.vectors.entries()) {
      vectors++;
      const dv = d.vectors[j];
      for (const k of [
        'id',
        'n',
        'digits',
        'kind',
        'tier',
        'status',
        'inner_ms',
        'wall_ms',
        'error',
      ])
        assert.equal(dv[k], v[k], `${run.id} ${lang} ${v.id} ${k}`);
      assert.deepStrictEqual(dv.factors, v.factors);
      assert.equal('stage_ms' in dv, 'stage_ms' in v, 'stage_ms presence');
      assert.equal('counters' in dv, 'counters' in v, 'counters presence');
      assert.deepStrictEqual(dv.stage_ms, v.stage_ms);
      assert.deepStrictEqual(dv.counters, v.counters);
    }
  }
}

// Sweeps: only the fields the UI reads survive; compare against an independent projection.
const SWEEP_TOP = [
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
const STAT = ['median', 'stdev', 'ci95_low', 'ci95_high', 'ci95_half', 'n'];
const BUCKET_STATS = ['elapsed_ms', 'wall_ms', 'cpu_ms', 'cpu_util', 'peak_rss_mb'];
const MAX_STAT = ['median', 'min', 'max', 'stdev', 'ci95_low', 'ci95_high', 'ci95_half'];
const SWEEP_LANG = [
  'family',
  'label',
  'runtime',
  'headline',
  'version',
  'max_digits_solved',
  'cutoff_digits',
];
const SWEEP_VEC = [
  'id',
  'digits',
  'n',
  'status',
  'error',
  'reason',
  'elapsed_ms',
  'wall_ms',
  'cpu_ms',
  'cpu_util',
  'peak_rss_mb',
  'stage_ms',
  'counters',
];

/**
 * Independent projection of a sweep document onto what the UI reads (v1 and v2).
 */
function projectSweep(rawDoc) {
  return {
    ...pick(rawDoc, SWEEP_TOP),
    languages: Object.fromEntries(
      Object.entries(rawDoc.languages).map(([k, l]) => [
        k,
        {
          ...pick(l, SWEEP_LANG),
          vectors: l.vectors.map((v) => pick(v, SWEEP_VEC)),
          ...(l.buckets?.some((b) => BUCKET_STATS.some((st) => b[st]?.ci95_low !== undefined))
            ? {
                buckets: l.buckets.map((b) => ({
                  digits: b.digits,
                  ...Object.fromEntries(
                    BUCKET_STATS.filter((st) => b[st]).map((st) => [st, pick(b[st], STAT)]),
                  ),
                })),
              }
            : {}),
          ...(l.rusage
            ? {
                rusage: {
                  ...pick(l.rusage, ['repeats']),
                  ...Object.fromEntries(
                    ['cpu_ms', 'cpu_util', 'peak_rss_mb', 'wall_ms']
                      .filter((st) => l.rusage[st])
                      .map((st) => [st, pick(l.rusage[st], STAT)]),
                  ),
                },
              }
            : {}),
        },
      ]),
    ),
  };
}
for (const [name, rawDoc, got] of [['sweep', raw.sweep, decoded.sweep]]) {
  const want = projectSweep(rawDoc);
  assert.deepStrictEqual(got, want, `${name} projection round-trips`);
  assert.deepEqual(Object.keys(got.languages), Object.keys(rawDoc.languages), `${name} languages`);
  for (const [k, l] of Object.entries(rawDoc.languages)) {
    assert.deepEqual(
      got.languages[k].vectors.map((v) => v.id),
      l.vectors.map((v) => v.id),
    );
    assert.equal(got.languages[k].max_digits_solved, l.max_digits_solved);
    assert.equal(got.languages[k].cutoff_digits, l.cutoff_digits);
    for (const v of got.languages[k].vectors) assert.ok(!('seed' in v), 'seed dropped');
    assert.ok(!('repeats' in got.languages[k]), 'raw repeats dropped');
  }
  assert.ok(
    !('vectors' in got) && !('seeds' in got) && !('warmup' in got),
    'unused fields dropped',
  );
}
assert.deepEqual(decoded.sweep.tiers, raw.sweep.tiers);

// Max test: every value shown on the Max charts comes from metrics/sweep-max.json.
const maxRaw = existsSync(join(metrics, 'sweep-max.json')) ? read('sweep-max') : null;
if (maxRaw && Object.keys(maxRaw.languages ?? {}).length) {
  const m = decoded.maxSweep;
  assert.ok(m, 'sweep-max is in the UI bundle');
  for (const k of [
    'recorded_at',
    'timeout_s',
    'start_digits',
    'step',
    'ceiling_digits',
    'per_digit',
  ])
    assert.equal(m[k], maxRaw[k], 'sweep-max ' + k);
  assert.deepStrictEqual(m.failure_reasons, maxRaw.failure_reasons ?? {});
  const entries = Object.entries(maxRaw.languages).filter(
    ([, l]) => l.threading == null || l.threading === 'st',
  );
  assert.deepEqual(
    m.languages.map((l) => l.key),
    entries.map(([k]) => k),
    'sweep-max languages',
  );
  for (const [i, [k, l]] of entries.entries()) {
    const d = m.languages[i];
    for (const field of [
      'family',
      'label',
      'version',
      'max_digits',
      'first_fail_digits',
      'first_fail_reasons',
    ])
      assert.deepStrictEqual(
        d[field],
        l[field] ?? (field === 'first_fail_reasons' ? [] : null),
        k + ' ' + field,
      );
    assert.equal(d.target, l.target ?? k);
    assert.equal(d.ceiling_reached, Boolean(l.ceiling_reached));
    assert.equal(
      d.mem_limit_mb,
      l.mem_limit_mb ?? maxRaw.mem_limits_mb?.[k] ?? maxRaw.mem_limit_mb ?? null,
    );
    assert.deepStrictEqual(d.runtime_args, l.runtime_settings?.args ?? [], k + ' runtime settings');
    const sizes = [...l.sizes].sort((a, b) => a.digits - b.digits);
    assert.equal(d.sizes.length, sizes.length);
    for (const [j, s] of sizes.entries()) {
      const mem = s.vectors.map((v) => v.peak_rss_mb).filter((v) => typeof v === 'number');
      assert.deepStrictEqual(
        d.sizes[j],
        {
          digits: s.digits,
          passed: Boolean(s.passed),
          solved: s.solved,
          total: s.total,
          failures: s.failures ?? [],
          elapsed_ms: s.elapsed_ms ? pick(s.elapsed_ms, MAX_STAT) : null,
          peak_rss_mb: mem.length ? Math.max(...mem) : null,
          cpu_ms: s.cpu_ms ? pick(s.cpu_ms, MAX_STAT) : null,
          cpu_util: s.cpu_util ? pick(s.cpu_util, MAX_STAT) : null,
          rss:
            s.peak_rss_mb && typeof s.peak_rss_mb === 'object'
              ? pick(s.peak_rss_mb, MAX_STAT)
              : null,
        },
        k + ' ' + s.digits + 'd',
      );
      if (s.passed) {
        const times = s.vectors.map((v) => v.elapsed_ms).sort((a, b) => a - b);
        const mid = Math.floor(times.length / 2);
        const med = times.length % 2 ? times[mid] : (times[mid - 1] + times[mid]) / 2;
        assert.ok(Math.abs(d.sizes[j].elapsed_ms.median - med) < 1e-6, k + ' median inner time');
      }
    }
  }
} else assert.equal(decoded.maxSweep, null);
const withoutMax = renderBundles({ ...readMetrics(metrics), sweepMax: null });
assert.equal(decodeUiBundle(JSON.parse(withoutMax.ui)).maxSweep, null, 'missing Max test');
assert.ok(!('sweep_max' in JSON.parse(withoutMax.full)), 'missing Max test is not downloaded');

// Full dataset: every metrics file intact.
const f = JSON.parse(full);
assert.equal(f.schema_version, 1);
assert.deepStrictEqual(f.runs, raw.runs);
assert.deepStrictEqual(f.sweep, raw.sweep);
assert.ok(!('sweep_quick' in f), 'Quick mode is gone');
if (maxRaw) assert.deepStrictEqual(f.sweep_max, maxRaw);
assert.deepStrictEqual(f.traces, raw.traces);
assert.deepStrictEqual(f.changelog, raw.changelog);

// Schema v2: CPU / memory columns, per-bucket 95% CI, rusage and environment round-trip, and the
// decoder still reads v1 (above) without any of them.
function stat(median, n = 5) {
  return {
    n,
    median,
    mean: median * 1.01,
    stdev: median * 0.1,
    min: median * 0.8,
    max: median * 1.3,
    ci95_low: median * 0.9,
    ci95_high: median * 1.1,
    ci95_half: median * 0.1,
  };
}
const v2Sweep = structuredClone(raw.sweep);
v2Sweep.schema_version = 2;
v2Sweep.repeats = 5;
v2Sweep.repeat_order = [['a', 'b']];
v2Sweep.environment = { cpu_model: 'Test CPU', cpu_cores: 8, ram_mb: 16000 };
for (const l of Object.values(v2Sweep.languages)) {
  l.vectors.forEach((v, i) => {
    if (v.status !== 'ok') return;
    v.cpu_ms = v.elapsed_ms * 1.1;
    v.cpu_util = 0.9;
    v.peak_rss_mb = 10 + i;
    v.repeats_elapsed_ms = [v.elapsed_ms];
  });
  l.rusage = {
    repeats: 5,
    cpu_ms: stat(120),
    cpu_util: stat(0.9),
    peak_rss_mb: stat(12),
    wall_ms: stat(150),
    minflt: 3,
  };
  l.repeats = [{ repeat: 0 }];
  l.buckets = [...new Set(l.vectors.map((v) => v.digits))].slice(0, 3).map((digits) => ({
    digits,
    total: 3,
    elapsed_ms: stat(2),
    wall_ms: stat(3),
    cpu_ms: stat(4),
    cpu_util: stat(0.5),
    peak_rss_mb: stat(6),
    rss_mb: stat(6),
  }));
}
const v2Max = structuredClone(maxRaw ?? { languages: {} });
for (const l of Object.values(v2Max.languages ?? {}))
  for (const s of l.sizes) {
    s.elapsed_ms = { ...stat(s.elapsed_ms?.median ?? 1), ...s.elapsed_ms };
    s.cpu_ms = stat(5);
    s.cpu_util = stat(1.01);
    s.peak_rss_mb = stat(7);
  }
v2Max.environment = { cpu_model: 'Test CPU', cpu_cores: 8, hostname: 'secret-host' };
const v2 = renderBundles({
  ...readMetrics(metrics),
  sweep: v2Sweep,
  sweepMax: maxRaw ? v2Max : null,
});
const v2Decoded = decodeUiBundle(JSON.parse(v2.ui));
assert.deepStrictEqual(v2Decoded.sweep, projectSweep(v2Sweep), 'v2 sweep round-trips');
assert.ok(
  Object.values(v2Decoded.sweep.languages).every(
    (l) => !l.vectors.some((v) => 'repeats_elapsed_ms' in v),
  ),
  'raw per-repeat arrays are dropped',
);
const someLang = Object.values(v2Decoded.sweep.languages)[0];
assert.equal(someLang.buckets[0].elapsed_ms.ci95_low, 1.8, 'bucket CI low');
assert.equal(someLang.buckets[0].elapsed_ms.ci95_high, 2.2, 'bucket CI high');
assert.equal(someLang.rusage.peak_rss_mb.median, 12, 'rusage RSS');
assert.equal(v2Decoded.sweep.environment.cpu_model, 'Test CPU');
if (maxRaw && Object.keys(maxRaw.languages ?? {}).length) {
  assert.equal(v2Decoded.maxSweep.environment.cpu_model, 'Test CPU');
  assert.ok(
    !('hostname' in v2Decoded.maxSweep.environment),
    'hostname is not published in the UI bundle',
  );
  const size = v2Decoded.maxSweep.languages[0].sizes[0];
  assert.ok(size.elapsed_ms.ci95_half > 0 && size.cpu_ms.median === 5 && size.rss.median === 7);
  assert.equal(size.cpu_util.ci95_high, 1.01 * 1.1);
}
assert.deepStrictEqual(JSON.parse(v2.full).sweep, v2Sweep, 'v2 full dataset keeps everything');
// v1 stays readable: no v2 fields appear.
if (raw.sweep.schema_version < 2)
  assert.ok(
    Object.values(decoded.sweep.languages).every((l) => !('buckets' in l)),
    'v1 sweep has no CI buckets',
  );

// Wrong schema must be rejected, never half-decoded.
assert.throws(() => decodeUiBundle({ ...JSON.parse(ui), schema_version: 999 }));

const kb = (n) => `${(n / 1024).toFixed(1)} KB`;
const sizes = (name, text) => {
  const b = Buffer.from(text);
  console.info(
    `${name}: ${kb(b.length)} minified, ${kb(gzipSync(b).length)} gzip, ${kb(brotliCompressSync(b).length)} brotli`,
  );
};
const original = ['runs', 'sweep'].map((n) => JSON.stringify(read(n))).join('');
sizes('runs+sweep (minified originals)', original);
sizes('qsp-ui-bundle.json', ui);
sizes('qsp-dataset-full.json', full);
console.info(`ok: ${raw.runs.runs.length} runs, ${vectors} run vectors verified`);

// Schema v3 (compact sweep.json): expansion rebuilds the schema v2 document; v1 / v2 pass through unchanged.
{
  const stored = read('sweep');
  const expanded = expandSweep(stored);
  if (isCompactSweep(stored)) {
    assert.equal(expanded.schema_version, 2, 'v3 sweep expands to schema v2');
    assert.ok(!('counters' in expanded.vectors[0]), 'expanded top-level vectors carry no counters');
    for (const [name, l] of Object.entries(expanded.languages)) {
      assert.ok(Array.isArray(l.vectors) && Array.isArray(l.buckets), name + ' aggregates rebuilt');
      for (const r of l.repeats ?? [])
        assert.ok(Array.isArray(r.buckets), name + ' repeat buckets rebuilt');
      assert.ok(!('counters_key_order' in l), name + ' compact-only key removed');
    }
    assert.equal(
      JSON.stringify(expanded),
      JSON.stringify(readMetrics(metrics).sweep),
      'data build expands v3',
    );
  } else {
    assert.equal(expanded, stored, 'v1 / v2 sweep passes through');
  }
  const v2 = { schema_version: 2, mode: 'full', vectors: [], languages: {} };
  assert.equal(expandSweep(v2), v2, 'v2 sweep passes through');
  assert.deepEqual(JSON.parse(full).sweep, expanded, 'download ships the expanded schema v2 sweep');
  // Cross-check against the Python expander (core/sweep_schema.py), which rebuilds the same v2 document.
  const py = spawnSync(
    'python3',
    [
      '-c',
      'import json,sys; sys.path.insert(0, sys.argv[1]); from sweep_schema import expand_sweep; json.dump(expand_sweep(json.load(open(sys.argv[2]))), sys.stdout, separators=(",", ":"))',
      join(metrics, '..', 'core'),
      join(metrics, 'sweep.json'),
    ],
    { encoding: 'utf8', maxBuffer: 1 << 30 },
  );
  assert.equal(py.status, 0, 'python expander runs: ' + py.stderr);
  assert.equal(
    JSON.stringify(expanded),
    JSON.stringify(JSON.parse(py.stdout)),
    'TS and Python expansions agree',
  );
}
