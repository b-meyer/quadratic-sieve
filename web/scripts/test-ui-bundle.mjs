// Round-trip test: builds the slim UI bundle from the real metrics/*.json, decodes it with the
// browser decoder, and checks every field the dashboard reads against the originals.
// Usage: node scripts/test-ui-bundle.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { brotliCompressSync, gzipSync } from 'node:zlib';
import { decodeUiBundle } from '../src/lib/uiBundle.ts';
import { buildBundles } from './data-bundles.ts';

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

// Full dataset: all five metrics files intact.
const f = JSON.parse(full);
assert.equal(f.schema_version, 1);
assert.deepStrictEqual(f.runs, raw.runs);
assert.deepStrictEqual(f.sweep, raw.sweep);
assert.deepStrictEqual(f.sweep_quick, raw.quick);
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
