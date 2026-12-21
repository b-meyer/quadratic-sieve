import type { RouteLocationRaw } from 'vue-router';

const LEGACY = /^#(metrics|algorithm|log)(?:\/([^?]*))?(?:\?(.*))?$/;

/**
 * Maps a legacy hash URL (`#metrics`, `#metrics/timings`, `#algorithm?t=n-1000036000099&s=1`,
 * `#log?cat=algorithm&lang=python`) to the equivalent path route with its params as the query.
 * Returns null for any other hash. The old Metrics dashboard now lives on Home (`/`) in Detailed
 * mode (`?detailed=1`), and its `metrics/<sub>` segment was never read, so it is dropped.
 */
export function legacyHashTarget(hash: string): RouteLocationRaw | null {
  const m = LEGACY.exec(hash);
  if (!m) return null;
  const query: Record<string, string> = {};
  new URLSearchParams(m[3] ?? '').forEach((v, k) => {
    query[k] = v;
  });
  if (m[1] === 'metrics') {
    query.detailed = '1';
    return { path: '/', query, hash: '' };
  }
  return { path: '/' + m[1], query, hash: '' };
}
