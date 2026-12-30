// Round-trip test: builds the slim UI bundle from the real metrics/*.json, decodes it with the
// browser decoder, and checks every field the dashboard reads against the originals.
// Usage: node scripts/test-ui-bundle.mjs
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { brotliCompressSync, gzipSync } from 'node:zlib';
import { decodeUiBundle } from '../src/lib/uiBundle.ts';
import { buildBundles, readMetrics, renderBundles } from './data-bundles.ts';

const metrics = join(dirname(fileURLToPath(import.meta.url)), '..', '..', 'metrics');
const read = (n) => JSON.parse(readFileSync(join(metrics, `${n}.json`), 'utf8'));
const raw = {
  runs: read('runs'),
  sweep: read('sweep'),
  quick: read('sweep-quick'),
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
];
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
  'stage_ms',
  'counters',
];
for (const [name, rawDoc, got] of [
  ['sweep', raw.sweep, decoded.sweep],
  ['sweep-quick', raw.quick, decoded.quickSweep],
]) {
  const want = {
    ...pick(rawDoc, SWEEP_TOP),
    languages: Object.fromEntries(
      Object.entries(rawDoc.languages).map(([k, l]) => [
        k,
        { ...pick(l, SWEEP_LANG), vectors: l.vectors.map((v) => pick(v, SWEEP_VEC)) },
      ]),
    ),
  };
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
    assert.ok(!('buckets' in got.languages[k]), 'buckets dropped');
  }
  assert.ok(
    !('vectors' in got) && !('seeds' in got) && !('warmup' in got),
    'unused fields dropped',
  );
}
assert.equal(decoded.quickSweep.mode, 'quick');
assert.deepEqual(decoded.quickSweep.anchor_digits, raw.quick.anchor_digits);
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
          elapsed_ms: s.elapsed_ms
            ? { median: s.elapsed_ms.median, min: s.elapsed_ms.min, max: s.elapsed_ms.max }
            : null,
          peak_rss_mb: mem.length ? Math.max(...mem) : null,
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
assert.deepStrictEqual(f.sweep_quick, raw.quick);
if (maxRaw) assert.deepStrictEqual(f.sweep_max, maxRaw);
assert.deepStrictEqual(f.traces, raw.traces);
assert.deepStrictEqual(f.changelog, raw.changelog);

// Wrong schema must be rejected, never half-decoded.
assert.throws(() => decodeUiBundle({ ...JSON.parse(ui), schema_version: 999 }));

const kb = (n) => `${(n / 1024).toFixed(1)} KB`;
const sizes = (name, text) => {
  const b = Buffer.from(text);
  console.info(
    `${name}: ${kb(b.length)} minified, ${kb(gzipSync(b).length)} gzip, ${kb(brotliCompressSync(b).length)} brotli`,
  );
};
const original = ['runs', 'sweep', 'sweep-quick'].map((n) => JSON.stringify(read(n))).join('');
sizes('runs+sweep+sweep-quick (minified originals)', original);
sizes('qsp-ui-bundle.json', ui);
sizes('qsp-dataset-full.json', full);
console.info(`ok: ${raw.runs.runs.length} runs, ${vectors} run vectors verified`);
