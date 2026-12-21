// Builds qsp-ui-bundle.json (slim columnar graphics bundle) and qsp-dataset-full.json (every
// metrics/*.json intact) from ../metrics into an output directory (default: web/.data-out).
// Usage: node scripts/build-data-bundles.mjs [--metrics <dir>] [--out <dir>]
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { brotliCompressSync, gzipSync } from 'node:zlib';
import { buildBundles, FULL_DATASET_NAME, UI_BUNDLE_NAME } from './data-bundles.ts';

const here = dirname(fileURLToPath(import.meta.url));

/**
 * Reads `--flag value` from argv.
 */
function flag(name, fallback) {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 && process.argv[i + 1] ? resolve(process.argv[i + 1]) : fallback;
}

/**
 * Formats a byte count as KB.
 */
const kb = (n) => `${(n / 1024).toFixed(1)} KB`;

/**
 * Builds both bundles and writes them to `out`; returns their paths and text.
 */
export function buildToDir(metricsDir, out) {
  const { ui, full } = buildBundles(metricsDir);
  mkdirSync(out, { recursive: true });
  const files = [
    [UI_BUNDLE_NAME, ui],
    [FULL_DATASET_NAME, full],
  ];
  for (const [name, text] of files) writeFileSync(join(out, name), text);
  return files.map(([name, text]) => ({ name, path: join(out, name), text }));
}

/**
 * Prints raw size, gzip and brotli for one rendered file.
 */
export function describe(name, text) {
  const buf = Buffer.from(text);
  return `${name}: ${kb(buf.length)} minified, ${kb(gzipSync(buf).length)} gzip, ${kb(brotliCompressSync(buf).length)} brotli`;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const out = flag('out', join(here, '..', '.data-out'));
  for (const f of buildToDir(flag('metrics', join(here, '..', '..', 'metrics')), out))
    console.info(describe(f.name, f.text));
  console.info(`written to ${out}`);
}
