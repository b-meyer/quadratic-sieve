import type { Counters, Run, Status, VectorResult } from './metrics';

export interface MergedCell {
  status: Status | null;
  inner_ms: number | null;
  wall_ms: number | null;
  factors: string[] | null;
  error: string | null;
  counters: Counters | null;
  cpu_ms?: number | null;
  peak_rss_mb?: number | null;
}

export interface MergedRow {
  id: string;
  n: string;
  digits: number | null;
  kind: string;
  tier: string;
  cells: Record<string, MergedCell>; // keyed by language name
}

// Union of vectors across all languages, preserving the first language's order,
// so the table/matrix scale to N languages even if they ran different subsets.
export function mergeVectors(run: Run, langs: string[]): MergedRow[] {
  const order: string[] = [];
  const meta = new Map<string, VectorResult>();
  for (const name of langs) {
    for (const v of run.languages[name]?.vectors ?? []) {
      if (!meta.has(v.id)) {
        meta.set(v.id, v);
        order.push(v.id);
      }
    }
  }
  return order.map((id) => {
    const base = meta.get(id)!;
    const cells: Record<string, MergedCell> = {};
    for (const name of langs) {
      const v = run.languages[name]?.vectors.find((x) => x.id === id);
      cells[name] = v
        ? {
            status: v.status,
            inner_ms: v.inner_ms,
            wall_ms: v.wall_ms,
            factors: v.factors,
            error: v.error,
            counters: v.counters ?? null,
            cpu_ms: v.cpu_ms ?? null,
            peak_rss_mb: v.peak_rss_mb ?? null,
          }
        : {
            status: null,
            inner_ms: null,
            wall_ms: null,
            factors: null,
            error: null,
            counters: null,
          };
    }
    return { id, n: base.n, digits: base.digits, kind: base.kind, tier: base.tier, cells };
  });
}
