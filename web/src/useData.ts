import { ref, shallowRef } from 'vue';
import type { MetricsDoc, Run, SweepDoc } from './metrics';

const doc = shallowRef<MetricsDoc | null>(null);
const runs = shallowRef<Run[]>([]);
const sweep = shallowRef<SweepDoc | null>(null);
const quickSweep = shallowRef<SweepDoc | null>(null);
const sweepError = ref<string | null>(null);
const loading = ref(true);
const error = ref<string | null>(null);

function sortRuns(list: Run[]): Run[] {
  // Oldest -> newest for history charts; views pick the latest via runs[last].
  return [...list].sort((a, b) => {
    const t = new Date(a.recorded_at).getTime() - new Date(b.recorded_at).getTime();
    return Number.isNaN(t) ? a.id.localeCompare(b.id) : t;
  });
}

export async function loadMetrics(): Promise<void> {
  loading.value = true;
  error.value = null;
  try {
    const url = import.meta.env.BASE_URL + 'data/runs.json';
    const res = await fetch(url, { cache: 'no-store' });
    if (!res.ok) throw new Error(`HTTP ${res.status} loading ${url}`);
    const data = (await res.json()) as MetricsDoc;
    doc.value = data;
    runs.value = sortRuns(data.runs ?? []);
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
    doc.value = { schema_version: 1, runs: [] };
    runs.value = [];
  } finally {
    loading.value = false;
  }
}

/**
 * Metrics/sweep.json (warm N-digit sweep); null when none was recorded yet.
 */
export async function loadSweep(): Promise<void> {
  sweepError.value = null;
  try {
    const url = import.meta.env.BASE_URL + 'data/sweep.json';
    const res = await fetch(url, { cache: 'no-store' });
    if (!res.ok) throw new Error(`HTTP ${res.status} loading ${url}`);
    const data = (await res.json()) as SweepDoc;
    sweep.value = data.languages && Object.keys(data.languages).length ? data : null;
  } catch (e) {
    sweepError.value = e instanceof Error ? e.message : String(e);
    sweep.value = null;
  }
}

/**
 * Metrics/sweep-quick.json (Quick bench); null when missing or empty.
 */
export async function loadQuickSweep(): Promise<void> {
  try {
    const url = import.meta.env.BASE_URL + 'data/sweep-quick.json';
    const res = await fetch(url, { cache: 'no-store' });
    if (!res.ok) throw new Error(`HTTP ${res.status} loading ${url}`);
    const data = (await res.json()) as SweepDoc;
    quickSweep.value = data.languages && Object.keys(data.languages).length ? data : null;
  } catch {
    quickSweep.value = null;
  }
}

export function useMetrics() {
  return {
    doc,
    runs,
    loading,
    error,
    loadMetrics,
    sweep,
    sweepError,
    loadSweep,
    quickSweep,
    loadQuickSweep,
  };
}
