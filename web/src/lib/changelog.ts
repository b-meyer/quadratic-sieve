// Types + loader for metrics/changelog.json (schema_version 1), maintained with core/log_entry.py.
import { ref, shallowRef } from 'vue';

export type LogCategory = 'algorithm' | 'language' | 'tooling';
export type LogKind = 'spec' | 'tuning' | 'added' | 'updated' | 'fix' | 'tooling';

export interface LogEntry {
  id: string;
  timestamp: string;
  category: LogCategory;
  kind: LogKind;
  title: string;
  summary: string;
  commit: string;
  spec_version: number | null;
  language: string | null;
  highlights: string[];
  metrics_commit: string | null;
}

export interface ChangelogDoc {
  schema_version: number;
  description?: string;
  entries: LogEntry[];
}

const doc = shallowRef<ChangelogDoc | null>(null);
const loading = ref(false);
const error = ref<string | null>(null);

/**
 * Loads metrics/changelog.json. The file is compiled into the site as a content-hashed lazy chunk
 * (served from /assets with immutable caching), so there is no runtime fetch.
 */
export async function loadChangelog(): Promise<void> {
  loading.value = true;
  error.value = null;
  try {
    const mod = await import('../../../metrics/changelog.json');
    const data = (mod.default ?? mod) as unknown as ChangelogDoc;
    doc.value = {
      ...data,
      entries: [...(data.entries ?? [])].sort((a, b) => b.timestamp.localeCompare(a.timestamp)),
    };
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
    doc.value = null;
  } finally {
    loading.value = false;
  }
}

export function useChangelog() {
  return { doc, loading, error, loadChangelog };
}

const LANG_LABELS: Record<string, string> = {
  csharp: 'C#',
  python: 'Python',
  'python-numpy': 'Python (NumPy)',
  rust: 'Rust',
  c: 'C',
  go: 'Go',
  cpp: 'C++',
  js: 'JavaScript',
  ts: 'TypeScript',
};
export const langLabel = (id: string | null): string => (id ? (LANG_LABELS[id] ?? id) : '');
