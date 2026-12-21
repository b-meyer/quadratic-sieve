import type { LocationQuery, Router } from 'vue-router';

/**
 * Flattens a vue-router query into plain strings (first value wins), the shape the pages read their
 * initial state from.
 */
export function queryParams(query: LocationQuery): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [k, v] of Object.entries(query)) {
    const first = Array.isArray(v) ? v[0] : v;
    if (first != null) out[k] = first;
  }
  return out;
}

/**
 * Replaces the current route's query without adding a history entry (the old `replaceState`
 * behaviour), so back stays meaningful and a refresh or shared link lands on the same state. Empty
 * values are dropped from the URL.
 */
export function replaceQuery(router: Router, params: Record<string, string>): Promise<unknown> {
  const query: Record<string, string> = {};
  for (const [k, v] of Object.entries(params)) if (v !== '') query[k] = v;
  return router.replace({ query });
}
