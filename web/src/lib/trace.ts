// Types + loader for metrics/traces.json (written by core/trace.py from the real Python implementation).
// The dashboard only replays this data — there is no Quadratic Sieve solver in the browser.
import { ref, shallowRef } from 'vue';

export interface FbPrime {
  p: number;
  /**
   * Legendre symbol (N/p): 1 = quadratic residue, −1 = never divides k² − N, 0 = p | N.
   */
  legendre: number;
  qr: boolean;
  kept_by_qr_filter: boolean;
  relations_using: number;
}

export interface TraceRelation {
  index: number;
  x: string;
  /**
   * X − ⌊√N⌋: position inside the sieve window.
   */
  offset: number;
  m: number;
  q: string;
  exponents: number[];
  parity: number[];
}

export interface ElimStep {
  col: number;
  pivot_row: number;
  swap_from: number;
  cleared: number[];
}

export interface NullVector {
  name: string;
  dep_index: number;
  free_column: number;
  relations: number[];
  summed_exponents: number[];
  all_even: boolean;
}

export interface SquarePair {
  dep_index: number;
  basis: number[];
  relations: number[];
  summed_exponents: number[];
  all_even: boolean;
  X: string;
  Y: string;
  x2_mod_n: string;
  y2_mod_n: string;
  congruent: boolean;
  gcd_minus: string;
  gcd_plus: string;
  trivial: boolean;
  factors: [string, string] | null;
}

export interface Trace {
  id: string;
  n: string;
  digits: number;
  bits: number;
  p: string | null;
  q: string | null;
  sqrt_n: string;
  sqrt_n_ceil: string;
  B: number;
  M: number;
  bound_formula: string;
  factor_base: FbPrime[];
  target_relations: number;
  sieve: {
    start: string;
    scanned: number;
    relations_found: number;
    hit_rate: number;
    unused_columns: number;
    non_qr_columns: number;
    qr_compatible_relations: number;
  };
  relations: TraceRelation[];
  elimination: {
    rows: number;
    cols: number;
    parity_matrix: string[];
    steps: ElimStep[];
    /**
     * Frame s+1 = frame s with these [row, "0/1 string"] replacements; frame 0 is parity_matrix
     * (frame s = matrix after s columns were processed)
     */
    frame_deltas: [number, string][][];
    rref: string[];
    rank: number;
    nullity: number;
    pivot_columns: number[];
    free_columns: number[];
    null_space: NullVector[];
  };
  dependencies_total: number;
  first_split_dep: number | null;
  square_pairs: SquarePair[];
  outcome: string;
}

export interface TraceDoc {
  schema_version: number;
  spec_version: number;
  generator: string;
  generated_at: string;
  git_commit: string | null;
  traces: Trace[];
}

const doc = shallowRef<TraceDoc | null>(null);
const loading = ref(false);
const error = ref<string | null>(null);

/**
 * Loads metrics/traces.json. The file is compiled into the site as a content-hashed lazy chunk
 * (served from /assets with immutable caching), so there is no runtime fetch.
 */
export async function loadTraces(): Promise<void> {
  loading.value = true;
  error.value = null;
  try {
    const mod = await import('../../../metrics/traces.json');
    doc.value = (mod.default ?? mod) as unknown as TraceDoc;
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
    doc.value = null;
  } finally {
    loading.value = false;
  }
}

export function useTraces() {
  return { doc, loading, error, loadTraces };
}

/**
 * 0/1 vector over the relations for a list of relation indices (display helper only).
 */
export function bitsOf(indices: number[], len: number): number[] {
  const out = new Array<number>(len).fill(0);
  for (const i of indices) out[i] = 1;
  return out;
}

/**
 * 15347 → "15,347" (works on decimal strings of any length).
 */
export const fmtInt = (s: string | number): string =>
  String(s).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
