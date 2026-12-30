// Shared by build-data-bundles.mjs, test-ui-bundle.mjs and the Vite plugin:
// reads metrics/*.json and renders the two published bundles as minified, deterministic JSON.
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { projectMax } from '../src/lib/maxData.ts';
import { buildFullDataset, encodeUiBundle } from '../src/lib/uiBundleEncode.ts';

export const UI_BUNDLE_NAME = 'qsp-ui-bundle.json';
export const FULL_DATASET_NAME = 'qsp-dataset-full.json';

const EMPTY: Record<string, unknown> = {
  runs: { schema_version: 1, runs: [] },
  sweep: { schema_version: 1, languages: {}, vectors: [] },
  'sweep-quick': { schema_version: 1, languages: {}, vectors: [] },
  'sweep-max': null,
  traces: { schema_version: 1, spec_version: 1, traces: [] },
  changelog: { schema_version: 1, entries: [] },
};

export interface MetricsParts {
  runs: Record<string, unknown>;
  sweep: Record<string, unknown>;
  sweepQuick: Record<string, unknown>;
  sweepMax: Record<string, unknown> | null;
  traces: unknown;
  changelog: unknown;
}

/**
 * Reads one metrics file, falling back to its empty document when it is not recorded yet.
 */
function readMetric(dir: string, name: string): any {
  const path = join(dir, `${name}.json`);
  return existsSync(path) ? JSON.parse(readFileSync(path, 'utf8')) : EMPTY[name];
}

/**
 * Parses every metrics/*.json document from `dir`.
 */
export function readMetrics(dir: string): MetricsParts {
  return {
    runs: readMetric(dir, 'runs'),
    sweep: readMetric(dir, 'sweep'),
    sweepQuick: readMetric(dir, 'sweep-quick'),
    sweepMax: readMetric(dir, 'sweep-max'),
    traces: readMetric(dir, 'traces'),
    changelog: readMetric(dir, 'changelog'),
  };
}

/**
 * Renders both bundles (minified JSON text) from already-parsed metrics.
 */
export function renderBundles(parts: MetricsParts): { ui: string; full: string } {
  const ui = encodeUiBundle(parts.runs, parts.sweep, parts.sweepQuick);
  const max = projectMax(parts.sweepMax);
  if (max) ui.sweep_max = max;
  return {
    ui: JSON.stringify(ui),
    full: JSON.stringify(
      buildFullDataset({
        runs: parts.runs,
        sweep: parts.sweep,
        sweep_quick: parts.sweepQuick,
        ...(parts.sweepMax ? { sweep_max: parts.sweepMax } : {}),
        traces: parts.traces,
        changelog: parts.changelog,
      }),
    ),
  };
}

/**
 * Reads metrics/*.json from `dir` and renders both bundles.
 */
export function buildBundles(dir: string): { ui: string; full: string } {
  return renderBundles(readMetrics(dir));
}

/**
 * Strong ETag for a rendered bundle (content hash).
 */
export function etagOf(text: string): string {
  return `"${createHash('sha256').update(text).digest('hex').slice(0, 32)}"`;
}
