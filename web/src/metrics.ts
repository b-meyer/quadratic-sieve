// Shared types and helpers for the QSP metrics schema (metrics/runs.json, schema_version 1).

export type Status = "PASS" | "XPASS" | "XFAIL" | "FAIL" | "TIMEOUT";

export interface VectorResult {
  id: string;
  n: string;
  digits: number | null;
  kind: string;
  tier: string;
  status: Status;
  inner_ms: number | null;
  wall_ms: number | null;
  factors: string[] | null;
  error: string | null;
}

export interface LangSummary {
  version: string | null;
  pass: number;
  xpass: number;
  xfail: number;
  fail: number;
  timeout: number;
  total: number;
  wall_ms: number;
  inner_ms: number;
  vectors: VectorResult[];
}

export interface Machine {
  os: string;
  arch: string;
  cpu: string | null;
}

export interface Run {
  id: string;
  recorded_at: string;
  git_commit: string | null;
  git_subject: string | null;
  spec_version: number | null;
  tier: string;
  note: string | null;
  machine: Machine;
  languages: Record<string, LangSummary>;
}

export interface MetricsDoc {
  schema_version: number;
  runs: Run[];
}

export const STATUSES: Status[] = ["PASS", "XPASS", "XFAIL", "FAIL", "TIMEOUT"];

// Deterministic colour per language, by registration order within a run.
const PALETTE = ["--c1", "--c2", "--c3", "--c4", "--c5", "--c6", "--c7", "--c8"];

export function langColors(langNames: string[]): Record<string, string> {
  const out: Record<string, string> = {};
  langNames.forEach((name, i) => {
    out[name] = `var(${PALETTE[i % PALETTE.length]})`;
  });
  return out;
}

export function langNames(run: Run | null): string[] {
  return run ? Object.keys(run.languages) : [];
}

export function shortCommit(sha: string | null): string {
  return sha ? sha.slice(0, 7) : "—";
}

export function fmtMs(ms: number | null | undefined): string {
  if (ms == null) return "—";
  if (ms >= 10000) return (ms / 1000).toFixed(2) + " s";
  if (ms >= 1000) return (ms / 1000).toFixed(2) + " s";
  if (ms >= 100) return ms.toFixed(0) + " ms";
  if (ms >= 1) return ms.toFixed(1) + " ms";
  return ms.toFixed(3) + " ms";
}

export function fmtDate(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, {
    year: "numeric", month: "short", day: "numeric",
    hour: "2-digit", minute: "2-digit",
  });
}

export function nLabel(n: string): string {
  return n.length <= 22 ? n : n.slice(0, 19) + "…";
}

// Vectors that have a measured timing worth charting (a real factoring, not an
// invalid/edge vector with no inner_ms).
export function timedVectors(lang: LangSummary): VectorResult[] {
  return lang.vectors.filter((v) => v.inner_ms != null && v.digits != null);
}
