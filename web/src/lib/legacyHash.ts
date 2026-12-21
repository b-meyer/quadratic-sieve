import type { RouteLocationRaw } from 'vue-router';

const LEGACY = /^#(metrics|algorithm|log)(?:\/([^?]*))?(?:\?(.*))?$/;

/**
 * Maps a legacy hash URL (`#metrics`, `#metrics/timings`, `#algorithm?t=n-1000036000099&s=1`,
 * `#log?cat=algorithm&lang=python`) to the equivalent path route with its params as the query.
 * Returns null for any other hash. The old `metrics/<sub>` segment was never read by the dashboard,
 * so it is dropped.
 */
export function legacyHashTarget(hash: string): RouteLocationRaw | null {
  const m = LEGACY.exec(hash);
  if (!m) return null;
  const query: Record<string, string> = {};
  new URLSearchParams(m[3] ?? '').forEach((v, k) => {
    query[k] = v;
  });
  const path = m[1] === 'metrics' ? '/' : '/' + m[1];
  return { path, query, hash: '' };
}
