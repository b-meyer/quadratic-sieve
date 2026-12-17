// Language-family / runtime metadata (core/langs.json -> metrics/runs.json + metrics/sweep.json).
// A "target" is one registered CLI (e.g. "csharp-net11"); several targets of one language share a family.
// Older recorded runs are keyed "python" / "csharp" and carry no metadata, so everything is inferred from the key.
import { computed, ref, shallowRef } from "vue";
import type { Run, SweepDoc } from "./metrics";

export interface LangMeta {
  family: string;
  label: string;
  runtime: string | null;
  headline: boolean;
}

const FAMILY_LABELS: Record<string, string> = { python: "Python", csharp: "C#", cpp: "C++", rust: "Rust", go: "Go", java: "Java", js: "JavaScript", ts: "TypeScript" };

export function familyLabel(family: string): string {
  return FAMILY_LABELS[family] ?? family;
}

const registry = shallowRef<Record<string, LangMeta>>({});
/** Targets whose metadata was actually recorded (core/langs.json era); legacy keys are only inferred. */
const recorded = shallowRef<Set<string>>(new Set());

/** Infer metadata for a key with no recorded metadata ("python", legacy "csharp", "csharp-net8", ...). */
export function inferMeta(name: string): LangMeta {
  const [family, rest] = name.split(/-(.*)/s);
  const net = rest?.match(/^net(\d+)/);
  const label = net ? `${familyLabel(family)} (.NET ${net[1]})` : rest ? `${familyLabel(family)} (${rest})` : familyLabel(family);
  return { family, label, runtime: net ? `net${net[1]}.0` : null, headline: true };
}

type Partialish = { family?: string; label?: string; runtime?: string | null; headline?: boolean };

/** Merge metadata recorded in runs / sweep (newest wins) over inferred defaults. */
export function registerMeta(runs: Run[], sweep: SweepDoc | null): void {
  const out: Record<string, LangMeta> = {};
  const rec = new Set<string>();
  const add = (name: string, m: Partialish) => {
    if (m.family != null || m.headline != null) rec.add(name);
    const base = out[name] ?? inferMeta(name);
    out[name] = {
      family: m.family ?? base.family,
      label: m.label ?? base.label,
      runtime: m.runtime ?? base.runtime,
      headline: m.headline ?? base.headline,
    };
  };
  for (const r of runs) for (const [n, l] of Object.entries(r.languages)) add(n, l as Partialish);
  for (const [n, l] of Object.entries(sweep?.languages ?? {})) add(n, l as Partialish);
  registry.value = out;
  recorded.value = rec;
}

export function isRecorded(name: string): boolean {
  return recorded.value.has(name);
}

/** Drop legacy keys (e.g. "csharp", pre multi-runtime) when their family also has recorded runtime targets. */
function withoutSuperseded(names: string[]): string[] {
  const recFamilies = new Set(names.filter(isRecorded).map((n) => langMeta(n).family));
  return names.filter((n) => isRecorded(n) || !recFamilies.has(langMeta(n).family));
}

export function langMeta(name: string): LangMeta {
  return registry.value[name] ?? inferMeta(name);
}

export function langLabel(name: string): string {
  return langMeta(name).label;
}

// --- colours: a fixed hue per target so a language keeps its colour in every view ------------
// Python: warm amber. C# runtimes: one cool ramp teal -> blue -> indigo -> violet (.NET 8 -> 11), clearly siblings.
const FIXED: Record<string, string> = {
  python: "--rt-python",
  "csharp-net8": "--rt-net8",
  "csharp-net9": "--rt-net9",
  "csharp-net10": "--rt-net10",
  "csharp-net11": "--rt-net11",
  csharp: "--rt-net10", // legacy key: those runs used .NET 10
};
const PALETTE = ["--c1", "--c2", "--c5", "--c4", "--c7", "--c8", "--c6", "--c3"];

export function colorFor(names: string[], name: string): string {
  if (FIXED[name]) return `var(${FIXED[name]})`;
  const others = names.filter((n) => !FIXED[n]);
  const i = Math.max(0, others.indexOf(name));
  return `var(${PALETTE[i % PALETTE.length]})`;
}

// --- runtime view switch ----------------------------------------------------------------------
/** "latest" = one headline target per family, "all" = every target, "family:<f>" = one family's runtimes. */
export type RuntimeView = "latest" | "all" | `family:${string}`;

const VIEW_KEY = "qsp.runtimeView";
function initialView(): RuntimeView {
  try {
    const v = localStorage.getItem(VIEW_KEY);
    if (v === "latest" || v === "all" || v?.startsWith("family:")) return v as RuntimeView;
  } catch { /* no storage */ }
  return "latest";
}
export const runtimeView = ref<RuntimeView>(initialView());
export function setRuntimeView(v: RuntimeView): void {
  runtimeView.value = v;
  try { localStorage.setItem(VIEW_KEY, v); } catch { /* no storage */ }
}

/** Families (in first-seen order) with more than one target among `names`. */
export function multiRuntimeFamilies(all: string[]): string[] {
  const names = withoutSuperseded(all);
  const count = new Map<string, number>();
  for (const n of names) { const f = langMeta(n).family; count.set(f, (count.get(f) ?? 0) + 1); }
  return [...count].filter(([, c]) => c > 1).map(([f]) => f);
}

/** Targets shown for a view, in registration order. */
export function visibleLangs(all: string[], view: RuntimeView): string[] {
  const names = withoutSuperseded(all);
  if (view === "all") return names;
  if (view.startsWith("family:")) {
    const f = view.slice(7);
    const sel = names.filter((n) => langMeta(n).family === f);
    return sel.length ? sel : visibleLangs(all, "latest");
  }
  const byFamily = new Map<string, string[]>();
  for (const n of names) { const f = langMeta(n).family; (byFamily.get(f) ?? byFamily.set(f, []).get(f)!).push(n); }
  const out: string[] = [];
  for (const group of byFamily.values()) {
    const heads = group.filter((n) => langMeta(n).headline);
    out.push(heads.length ? heads[heads.length - 1] : group[group.length - 1]);
  }
  return names.filter((n) => out.includes(n));
}

/** Preferred speed-up baseline for a view: the oldest runtime in a single-family drill-down (e.g. .NET 8). */
export function preferredBaseline(names: string[], view: RuntimeView): string | null {
  if (!view.startsWith("family:") || names.length < 2) return null;
  const ver = (n: string) => Number(langMeta(n).runtime?.match(/(\d+)/)?.[1] ?? Infinity);
  return [...names].sort((a, b) => ver(a) - ver(b))[0] ?? null;
}

export const isDrillDown = computed(() => runtimeView.value.startsWith("family:"));
