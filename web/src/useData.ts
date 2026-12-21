// Stale-while-revalidate store for the slim UI bundle (qsp-ui-bundle.json).
//
// One conditional GET serves Home, Variants and every chart. The raw bundle text is cached in
// localStorage (`qsp:v<schema>:ui-bundle` = { etag, savedAt, raw }) and decoded into module-level
// shallowRefs, so repeat visits render real data on the first client frame and only re-decode when
// the server's ETag changes. localStorage is strictly best-effort; everything also works from
// memory + network alone. Nothing here touches window/localStorage on the server (prerender).
import { ref, shallowRef } from 'vue';
import { decodeUiBundle, UI_BUNDLE_SCHEMA } from './lib/uiBundle';
import type { UiBundle } from './lib/uiBundle';
import type { MetricsDoc, Run, SweepDoc } from './metrics';

/**
 * Where the data blobs live: `VITE_DATA_BASE_URL` (Azure Blob container) or the site's own /data.
 */
export const DATA_BASE_URL = (
  import.meta.env.VITE_DATA_BASE_URL || `${import.meta.env.BASE_URL}data`
).replace(/\/+$/, '');
const BUNDLE_URL = `${DATA_BASE_URL}/qsp-ui-bundle.json`;
/**
 * The downloadable complete dataset; only ever linked to, never fetched or cached by the app.
 */
export const FULL_DATASET_URL = `${DATA_BASE_URL}/qsp-dataset-full.json`;

const KEY_PREFIX = 'qsp:v';
const STORAGE_KEY = `${KEY_PREFIX}${UI_BUNDLE_SCHEMA}:ui-bundle`;
/**
 * Navigating between pages does not re-ask the server more often than this (Refresh forces it).
 */
const MIN_REVALIDATE_MS = 30_000;

const doc = shallowRef<MetricsDoc | null>(null);
const runs = shallowRef<Run[]>([]);
const sweep = shallowRef<SweepDoc | null>(null);
const quickSweep = shallowRef<SweepDoc | null>(null);
const sweepError = ref<string | null>(null);
/**
 * True only while there is nothing to show yet (first visit); background refreshes use
 * `revalidating`.
 */
const loading = ref(true);
const revalidating = ref(false);
const error = ref<string | null>(null);

interface Stored {
  etag: string | null;
  savedAt: number;
  raw: string;
}

const isClient = typeof window !== 'undefined';
let hydrated = false;
let currentEtag: string | null = null;
let currentRaw: string | null = null;
let lastValidated = 0;
let generation = 0;
let inflight: Promise<void> | null = null;

function sortRuns(list: Run[]): Run[] {
  // Oldest -> newest for history charts; views pick the latest via runs[last].
  return [...list].sort((a, b) => {
    const t = new Date(a.recorded_at).getTime() - new Date(b.recorded_at).getTime();
    return Number.isNaN(t) ? a.id.localeCompare(b.id) : t;
  });
}

const nonEmpty = (s: SweepDoc): SweepDoc | null =>
  s.languages && Object.keys(s.languages).length ? s : null;

const hasData = (): boolean => doc.value !== null;

function storage(): Storage | null {
  if (!isClient) return null;
  try {
    return window.localStorage;
  } catch {
    return null; // blocked storage (private mode / disabled cookies)
  }
}

/**
 * Decodes a raw bundle and swaps it into the shared refs (one assignment each, so computeds only
 * re-run when the content really changed).
 */
function apply(raw: string, etag: string | null): void {
  const decoded = decodeUiBundle(JSON.parse(raw) as UiBundle);
  doc.value = decoded.doc;
  runs.value = sortRuns(decoded.doc.runs ?? []);
  sweep.value = nonEmpty(decoded.sweep);
  quickSweep.value = nonEmpty(decoded.quickSweep);
  currentRaw = raw;
  currentEtag = etag;
  generation++;
  error.value = null;
  sweepError.value = null;
  loading.value = false;
}

function parseStored(text: string | null): Stored | null {
  if (!text) return null;
  try {
    const s = JSON.parse(text) as Partial<Stored>;
    return typeof s.raw === 'string'
      ? { etag: s.etag ?? null, savedAt: s.savedAt ?? 0, raw: s.raw }
      : null;
  } catch {
    return null;
  }
}

function persist(raw: string, etag: string | null): void {
  try {
    const entry: Stored = { etag, savedAt: Date.now(), raw };
    storage()?.setItem(STORAGE_KEY, JSON.stringify(entry));
  } catch {
    // Quota exceeded / private mode: keep working from memory and the network.
  }
}

/**
 * Adopts a cache entry written by another tab (or read at startup) unless it is what we have.
 */
function adopt(stored: Stored | null): void {
  if (!stored || stored.raw === currentRaw) return;
  if (stored.etag && stored.etag === currentEtag) return;
  try {
    apply(stored.raw, stored.etag);
  } catch {
    // Corrupt or foreign entry: ignore it, the network path will repair the cache.
  }
}

/**
 * Client-only, idempotent: drops cache keys of older schema versions, renders from localStorage
 * synchronously and starts listening for newer data saved by other tabs.
 */
export function hydrateFromStorage(): void {
  if (hydrated || !isClient) return;
  hydrated = true;
  const ls = storage();
  if (!ls) return;
  try {
    for (let i = ls.length - 1; i >= 0; i--) {
      const k = ls.key(i);
      if (k?.startsWith(KEY_PREFIX) && !k.startsWith(`${KEY_PREFIX}${UI_BUNDLE_SCHEMA}:`))
        ls.removeItem(k);
    }
    const stored = parseStored(ls.getItem(STORAGE_KEY));
    if (stored) {
      try {
        apply(stored.raw, stored.etag);
        lastValidated = 0; // cached data is by definition not yet validated this session
      } catch {
        ls.removeItem(STORAGE_KEY);
      }
    }
  } catch {
    // storage unreadable: network only
  }
  window.addEventListener('storage', (e) => {
    if (e.key === STORAGE_KEY && e.newValue) adopt(parseStored(e.newValue));
  });
}

async function revalidateOnce(): Promise<void> {
  const gen = generation;
  try {
    const headers: Record<string, string> = {};
    if (hasData() && currentEtag) headers['If-None-Match'] = currentEtag;
    const res = await fetch(BUNDLE_URL, { headers });
    if (res.status === 304) {
      lastValidated = Date.now();
      return;
    }
    if (!res.ok) throw new Error(`HTTP ${res.status} loading ${BUNDLE_URL}`);
    const etag = res.headers.get('ETag');
    const raw = await res.text();
    lastValidated = Date.now();
    if (gen !== generation) return; // another tab / request already delivered newer data
    if (hasData() && (raw === currentRaw || (etag && etag === currentEtag))) {
      currentEtag = etag ?? currentEtag; // same content: no swap, no recompute
      return;
    }
    apply(raw, etag);
    persist(raw, etag);
  } catch (e) {
    // Keep whatever is on screen; only surface the failure when there is nothing to show.
    if (!hasData()) {
      const msg = e instanceof Error ? e.message : String(e);
      error.value = msg;
      sweepError.value = msg;
    } else console.warn('QSP data refresh failed; showing cached results', e);
  }
}

/**
 * Loads the UI bundle: renders cached data immediately (client) and revalidates it in the
 * background with one conditional GET. Concurrent calls share one request. `force` skips the
 * recently-validated shortcut (Refresh button).
 */
export function loadMetrics(force = false): Promise<void> {
  hydrateFromStorage();
  if (inflight) return inflight;
  if (!isClient) return Promise.resolve();
  if (hasData() && !force && Date.now() - lastValidated < MIN_REVALIDATE_MS)
    return Promise.resolve();
  if (!hasData()) loading.value = true;
  revalidating.value = true;
  inflight = revalidateOnce().finally(() => {
    inflight = null;
    revalidating.value = false;
    if (!hasData()) loading.value = false;
  });
  return inflight;
}

/**
 * Sweep data ships in the same bundle as the runs; kept so callers keep working.
 */
export const loadSweep = loadMetrics;

/**
 * Quick-bench data ships in the same bundle as the runs; kept so callers keep working.
 */
export const loadQuickSweep = loadMetrics;

export function useMetrics() {
  return {
    doc,
    runs,
    loading,
    revalidating,
    error,
    loadMetrics,
    sweep,
    sweepError,
    loadSweep,
    quickSweep,
    loadQuickSweep,
  };
}
