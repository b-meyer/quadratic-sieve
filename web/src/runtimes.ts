// Language-family / runtime metadata (core/langs.json -> metrics/runs.json + metrics/sweep.json).
// A "target" is one registered CLI (e.g. "csharp-net11"); several targets of one language share a family.
// Older recorded runs are keyed "python" / "csharp" (mostly without metadata), so everything is inferred from the key.
import { computed, ref, shallowRef } from "vue";
import type { Run, SweepDoc } from "./metrics";

export interface LangMeta {
  family: string;
  label: string;
  runtime: string | null;
  headline: boolean;
}

const FAMILY_LABELS: Record<string, string> = { python: "Python", csharp: "C#", c: "C", cpp: "C++", rust: "Rust", go: "Go", java: "Java", js: "JavaScript", ts: "TypeScript" };

export function familyLabel(family: string): string {
  return FAMILY_LABELS[family] ?? family;
}

const registry = shallowRef<Record<string, LangMeta>>({});
/** Targets whose metadata was actually recorded (core/langs.json era); legacy keys are only inferred. */
const recorded = shallowRef<Set<string>>(new Set());

/** Infer metadata for a key with no recorded metadata ("python", legacy "csharp", "csharp-net8", "python-3.12", ...). */
export function inferMeta(name: string): LangMeta {
  const [family, rest] = name.split(/-(.*)/s);
  const net = rest?.match(/^net(\d+)/);
  const cpy = family === "python" ? rest?.match(/^(\d+\.\d+)(t?)$/) : null;
  const pypy = family === "python" && !!rest?.startsWith("pypy");
  const mode = net && rest?.endsWith("-aot") ? " NativeAOT" : "";
  const label = net ? `${familyLabel(family)} (.NET ${net[1]}${mode})` : pypy ? `${familyLabel(family)} (PyPy ${rest!.slice(4) || "3"})`
    : cpy ? `${familyLabel(family)} (${cpy[1]}${cpy[2]}${cpy[2] ? " free-threaded" : ""})`
    : rest ? `${familyLabel(family)} (${rest})` : familyLabel(family);
  const runtime = net ? `net${net[1]}.0` : cpy ? `cpython-${cpy[1]}${cpy[2]}` : pypy ? rest! : null;
  return { family, label, runtime, headline: true };
}

/** Pre multi-runtime keys: "python" ran system CPython 3.13, "csharp" ran .NET 10. */
export const LEGACY_KEYS: Record<string, string> = { python: "python-3.13", csharp: "csharp-net10" };

/** Sort key within a family: CPython / .NET by version (3.12 < 3.13, net8 < net11), alternative runtimes (PyPy) after. */
/** [alternative runtime?, major, minor, free-threaded?] so e.g. CPython 3.13 < 3.13t < 3.14 < 3.14t < 3.15. */
export function runtimeOrder(name: string): [number, number, number, number] {
  const rt = langMeta(name).runtime ?? "";
  const alt = /pypy|numpy|graal/i.test(rt) ? 1 : 0;
  const m = rt.match(/(\d+)(?:\.(\d+))?(t\b)?/);
  return [alt, m ? Number(m[1]) : Infinity, m?.[2] != null ? Number(m[2]) : 0, m?.[3] ? 1 : 0];
}
export function compareRuntimes(a: string, b: string): number {
  const p = runtimeOrder(a), q = runtimeOrder(b);
  return p[0] - q[0] || p[1] - q[1] || p[2] - q[2] || p[3] - q[3];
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

/** Drop legacy keys ("python" / "csharp", pre multi-runtime) when their family also has runtime targets. */
function withoutSuperseded(names: string[]): string[] {
  const modern = (n: string) => isRecorded(n) && !(n in LEGACY_KEYS);
  const recFamilies = new Set(names.filter(modern).map((n) => langMeta(n).family));
  return names.filter((n) => modern(n) || !recFamilies.has(langMeta(n).family));
}

export function langMeta(name: string): LangMeta {
  if (isAvgKey(name)) {
    const family = avgFamily(name);
    const members = familyMembers(Object.keys(registry.value), family);
    if (members.length <= 1) return { family, label: members.length ? langLabel(members[0]) : familyLabel(family), runtime: null, headline: false };
    return { family, label: familyLabel(family) + " (avg)", runtime: null, headline: false };
  }
  return registry.value[name] ?? inferMeta(name);
}

export function langLabel(name: string): string {
  return langMeta(name).label;
}

// --- colours: a fixed hue per target so a language keeps its colour in every view ------------
// Python runtimes: one warm ramp amber -> orange -> coral -> rose (CPython 3.12 -> 3.13 -> 3.14 -> PyPy 3);
// free-threaded 3.13t / 3.14t are lighter tints of their GIL sibling, 3.15 a deep red.
// C# runtimes: one cool ramp teal -> blue -> indigo -> violet (.NET 8 -> 11). Siblings read as one family.
const FIXED: Record<string, string> = {
  "python-3.12": "--rt-py312",
  "python-3.13": "--rt-py313",
  "python-3.13t": "--rt-py313t",
  "python-3.14": "--rt-py314",
  "python-3.14t": "--rt-py314t",
  "python-3.15": "--rt-py315",
  "python-pypy3": "--rt-pypy",
  "python-numpy": "--rt-pynumpy",
  python: "--rt-py313", // legacy key: those runs used system CPython 3.13
  "csharp-net8": "--rt-net8",
  "csharp-net9": "--rt-net9",
  "csharp-net10": "--rt-net10",
  "csharp-net11": "--rt-net11",
  csharp: "--rt-net10", // legacy key: those runs used .NET 10
  rust: "--rt-rust", // recorded runs before the rust -> rust-1.100 rename
  "rust-1.100": "--rt-rust",
  c: "--rt-c", // recorded runs before the c -> c-gcc14 rename
  "c-gcc14": "--rt-c",
  go: "--rt-go", // recorded runs before the go -> go-1.27 rename
  "go-1.27": "--rt-go",
  js: "--rt-js", // recorded runs before the js -> js-node24 rename
  "js-node24": "--rt-js",
};
/** Families drawn in one fixed colour; extra runtimes of these families inherit it (see colorFor). */
const FAMILY_FIXED: Record<string, string> = { js: "--rt-js", go: "--rt-go", rust: "--rt-rust", c: "--rt-c" };

const PALETTE = ["--c1", "--c2", "--c5", "--c4", "--c7", "--c8", "--c6", "--c3"];

export function colorFor(names: string[], name: string): string {
  if (isAvgKey(name)) {
    const family = avgFamily(name);
    const known = [...new Set([...Object.keys(registry.value), ...names.filter((n) => !isAvgKey(n))])];
    const rep = familyRepresentative(known, family);
    if (rep) return colorFor(known, rep);
  }
  if (FIXED[name]) return `var(${FIXED[name]})`;
  // Additional runtimes of a single-colour family (js-bun, js-deno, ...) share the family's fixed hue.
  const fam = FAMILY_FIXED[langMeta(name).family];
  if (fam) return `var(${fam})`;
  const others = names.filter((n) => !FIXED[n]);
  const i = Math.max(0, others.indexOf(name));
  return `var(${PALETTE[i % PALETTE.length]})`;
}

// --- synthetic family-average series (Avg view) ------------------------------------------------
/** Avg view series key for a family: "avg:python". Never a recorded target; data layers aggregate the family's runtimes. */
export const AVG_PREFIX = "avg:";
export function avgKey(family: string): string {
  return AVG_PREFIX + family;
}
export function isAvgKey(name: string): boolean {
  return name.startsWith(AVG_PREFIX);
}
export function avgFamily(name: string): string {
  return name.slice(AVG_PREFIX.length);
}

// --- runtime view switch ----------------------------------------------------------------------
/**
 * "best" = the fastest runtime of each family, "avg" = one averaged series per family,
 * "all" = every target, "family:<f>" = one family's runtimes.
 */
export type RuntimeView = "best" | "avg" | "all" | `family:${string}`;

const VIEW_KEY = "qsp.runtimeView";
function initialView(): RuntimeView {
  try {
    const v = localStorage.getItem(VIEW_KEY);
    if (v === "latest") return "best"; // migrated from the former "Latest per language" view
    if (v === "best" || v === "avg" || v === "all" || v?.startsWith("family:")) return v as RuntimeView;
  } catch { /* no storage */ }
  return "best";
}
export const runtimeView = ref<RuntimeView>(initialView());
export function setRuntimeView(v: RuntimeView): void {
  runtimeView.value = v;
  try { localStorage.setItem(VIEW_KEY, v); } catch { /* no storage */ }
}

/** Every language family present among `names`, in first-seen order (single-runtime families included). */
export function allFamilies(all: string[]): string[] {
  const out: string[] = [];
  for (const n of withoutSuperseded(all)) { const f = langMeta(n).family; if (!out.includes(f)) out.push(f); }
  return out;
}

/** Registered targets of one family, in registration order. */
export function familyMembers(all: string[], family: string): string[] {
  return withoutSuperseded(all).filter((n) => langMeta(n).family === family);
}

/** The family's representative target for colour / fallback: its headline target, else its last registered one. */
export function familyRepresentative(all: string[], family: string): string | null {
  const m = familyMembers(all, family);
  const heads = m.filter((n) => langMeta(n).headline);
  return heads.length ? heads[heads.length - 1] : m[m.length - 1] ?? null;
}

/**
 * Series shown for a view, in registration order. "best" needs `bestOf` (family -> fastest target for the active
 * source); without it, or for a family it cannot score, the family's headline target is used.
 * "avg" returns one synthetic avg:<family> key per family.
 */
export function visibleLangs(all: string[], view: RuntimeView, bestOf?: (family: string) => string | null): string[] {
  const names = withoutSuperseded(all);
  if (view === "all") return names;
  if (view === "avg") return allFamilies(all).map(avgKey);
  if (view.startsWith("family:")) {
    const f = view.slice(7);
    const sel = names.filter((n) => langMeta(n).family === f);
    return sel.length ? sel : visibleLangs(all, "best");
  }
  const out: string[] = [];
  for (const f of allFamilies(all)) {
    const pick = bestOf?.(f) ?? familyRepresentative(all, f);
    if (pick) out.push(pick);
  }
  return names.filter((n) => out.includes(n));
}

/** Real targets behind a view (Avg -> every target), for tables / matrices / parity that look rows up by target key. */
export function underlyingLangs(all: string[], view: RuntimeView, bestOf?: (family: string) => string | null): string[] {
  if (view === "avg") return withoutSuperseded(all);
  return visibleLangs(all, view, bestOf);
}

/** Preferred speed-up baseline for a view: the oldest mainline runtime in a single-family drill-down (.NET 8, CPython 3.12). */
export function preferredBaseline(names: string[], view: RuntimeView): string | null {
  if (!view.startsWith("family:") || names.length < 2) return null;
  return [...names].sort(compareRuntimes)[0] ?? null;
}

export const isDrillDown = computed(() => runtimeView.value.startsWith("family:"));
