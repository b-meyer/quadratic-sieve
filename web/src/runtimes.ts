// Language-family / runtime metadata (core/langs.json -> metrics/runs.json + metrics/sweep.json).
// A "target" is one registered CLI (e.g. "csharp-net11"); several targets of one language share a family.
// Older recorded runs are keyed "python" / "csharp" (mostly without metadata), so everything is inferred from the key.
import { ref, shallowRef } from 'vue';
import type { Run, SweepDoc } from './metrics';

export interface LangMeta {
  family: string;
  label: string;
  runtime: string | null;
  headline: boolean;
}

const FAMILY_LABELS: Record<string, string> = {
  python: 'Python',
  csharp: 'C#',
  c: 'C',
  cpp: 'C++',
  rust: 'Rust',
  go: 'Go',
  java: 'Java',
  js: 'JavaScript',
  ts: 'TypeScript',
};

export function familyLabel(family: string): string {
  return FAMILY_LABELS[family] ?? family;
}

const registry = shallowRef<Record<string, LangMeta>>({});
/**
 * Targets whose metadata was actually recorded (core/langs.json era); legacy keys are only
 * inferred.
 */
const recorded = shallowRef<Set<string>>(new Set());

/**
 * Infer metadata for a key with no recorded metadata ("python", legacy "csharp", "csharp-net8",
 * "python-3.12", ...).
 */
export function inferMeta(name: string): LangMeta {
  const [family, rest] = name.split(/-(.*)/s);
  const net = rest?.match(/^net(\d+)/);
  const cpy = family === 'python' ? rest?.match(/^(\d+\.\d+)(t?)$/) : null;
  const pypy = family === 'python' && !!rest?.startsWith('pypy');
  const mode = net && rest?.endsWith('-aot') ? ' NativeAOT' : '';
  const label = net
    ? `${familyLabel(family)} (.NET ${net[1]}${mode})`
    : pypy
      ? `${familyLabel(family)} (PyPy ${rest.slice(4) || '3'})`
      : cpy
        ? `${familyLabel(family)} (${cpy[1]}${cpy[2]}${cpy[2] ? ' free-threaded' : ''})`
        : rest
          ? `${familyLabel(family)} (${rest})`
          : familyLabel(family);
  const runtime = net ? `net${net[1]}.0` : cpy ? `cpython-${cpy[1]}${cpy[2]}` : pypy ? rest : null;
  return { family, label, runtime, headline: true };
}

/**
 * Pre multi-runtime keys: "python" ran system CPython 3.13, "csharp" ran .NET 10.
 */
export const LEGACY_KEYS: Record<string, string> = {
  python: 'python-3.13',
  csharp: 'csharp-net10',
};

/**
 * Sort key within a family: CPython / .NET by version (3.12 < 3.13, net8 < net11), alternative
 * runtimes (PyPy) after.
 */
/**
 * [alternative runtime?, major, minor, free-threaded?] so e.g. CPython 3.13 < 3.13t < 3.14 < 3.14t
 * < 3.15.
 */
export function runtimeOrder(name: string): [number, number, number, number] {
  const rt = langMeta(name).runtime ?? '';
  const alt = /pypy|numpy|graal/i.test(rt) ? 1 : 0;
  const m = rt.match(/(\d+)(?:\.(\d+))?(t\b)?/);
  return [alt, m ? Number(m[1]) : Infinity, m?.[2] != null ? Number(m[2]) : 0, m?.[3] ? 1 : 0];
}
export function compareRuntimes(a: string, b: string): number {
  const p = runtimeOrder(a),
    q = runtimeOrder(b);
  return p[0] - q[0] || p[1] - q[1] || p[2] - q[2] || p[3] - q[3];
}

type Partialish = { family?: string; label?: string; runtime?: string | null; headline?: boolean };

/**
 * Merge metadata recorded in runs / sweep (newest wins) over inferred defaults.
 */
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
  for (const r of runs) for (const [n, l] of Object.entries(r.languages)) add(n, l);
  for (const [n, l] of Object.entries(sweep?.languages ?? {})) add(n, l);
  registry.value = out;
  recorded.value = rec;
}

export function isRecorded(name: string): boolean {
  return recorded.value.has(name);
}

/**
 * Drop legacy keys ("python" / "csharp", pre multi-runtime) when their family also has runtime
 * targets.
 */
function withoutSuperseded(names: string[]): string[] {
  const modern = (n: string) => isRecorded(n) && !(n in LEGACY_KEYS);
  const recFamilies = new Set(names.filter(modern).map((n) => langMeta(n).family));
  return names.filter((n) => modern(n) || !recFamilies.has(langMeta(n).family));
}

export function langMeta(name: string): LangMeta {
  if (isAvgKey(name)) {
    const family = avgFamily(name);
    const members = familyMembers(Object.keys(registry.value), family);
    if (members.length <= 1)
      return {
        family,
        label: members.length ? langLabel(members[0]) : familyLabel(family),
        runtime: null,
        headline: false,
      };
    return { family, label: familyLabel(family) + ' (avg)', runtime: null, headline: false };
  }
  return registry.value[name] ?? inferMeta(name);
}

export function langLabel(name: string): string {
  return langMeta(name).label;
}

// --- colours: one brand colour per language, one fixed colour per variant -----------------------
// Each language family has a brand colour taken from its logo / branding (FAMILY_BRAND below).
// Each registered variant has a fixed hex colour, committed in VARIANT_COLORS: the family's brand
// HSL plus a hue offset within +/-10 and a saturation offset within +/-5, both drawn once from a
// random source when the palette was generated, and a lightness offset scaled from -15 on the
// first variant of the language to +15 on the last, by rank in the chart order within the family
// (S and L clamped to 0-100, hue wrapped). Nothing is randomised at runtime, so colours are
// identical on every page load and build, and the same in the light and dark themes.
// A family's average series (avg:<family>) uses the family's brand base colour. Family nodes use
// the colour of the family's representative target (its headline target). A target without a committed colour falls back to its family's brand
// colour; a family without a brand colour falls back to the accent colour.
interface FamilyBrand {
  hex: string;
  hsl: [number, number, number];
}
/**
 * Brand colours: C #A9BACD (K&R cover logo), Rust #F74C00 (Ferris), C# #512BD4 (2023 logo / .NET),
 * Go #00ADD8 (Go Brand Book "Gopher Blue"), JavaScript #F7DF1E (JS logo), Python #306998 (logo
 * blue).
 */
const FAMILY_BRAND: Record<string, FamilyBrand> = {
  c: { hex: '#A9BACD', hsl: [211.7, 26.5, 73.3] },
  rust: { hex: '#F74C00', hsl: [18.5, 100, 48.4] },
  csharp: { hex: '#512BD4', hsl: [253.5, 66.3, 50] },
  go: { hex: '#00ADD8', hsl: [191.9, 100, 42.4] },
  js: { hex: '#F7DF1E', hsl: [53.4, 93.1, 54.3] },
  python: { hex: '#306998', hsl: [207.1, 52, 39.2] },
};

/**
 * Committed variant colours (hue +/-10 and saturation +/-5 drawn once; lightness scaled +/-15 by
 * rank within the family, of the family brand HSL).
 */
const VARIANT_COLORS: Record<string, string> = {
  'python-3.12': '#1D445F', // python: hsl(204.38, 53.13%, 24.22%), offset -2.7323, +1.1302, -15, rank 1/6
  'python-3.13': '#225678', // python: hsl(203.76, 55.68%, 30.22%), offset -3.3526, +3.6782, -9, rank 2/6
  'python-3.14': '#286090', // python: hsl(207.72, 56.41%, 36.22%), offset +0.6034, +4.4061, -3, rank 3/6
  'python-3.15': '#3766A1', // python: hsl(213.45, 49.33%, 42.22%), offset +6.3373, -2.6661, +3, rank 4/6
  'python-pypy3': '#3987BD', // python: hsl(204.69, 53.87%, 48.22%), offset -2.4295, +1.8653, +9, rank 5/6
  'python-numpy': '#508EC5', // python: hsl(208.08, 49.99%, 54.22%), offset +0.9634, -2.0098, +15, rank 6/6
  'csharp-net8': '#3C2093', // csharp: hsl(254.6, 64.66%, 35%), offset +1.1091, -1.616, -15, rank 1/8
  'csharp-net9': '#3A26B8', // csharp: hsl(248.17, 65.63%, 43.57%), offset -5.3232, -0.6396, -6.4286, rank 3/8
  'csharp-net10': '#5338D2', // csharp: hsl(250.44, 63.05%, 52.14%), offset -3.0517, -3.2257, +2.1429, rank 5/8
  'csharp-net11': '#6D5ADB', // csharp: hsl(248.56, 64.23%, 60.71%), offset -4.9291, -2.0443, +10.7143, rank 7/8
  'csharp-net8-aot': '#4221A8', // csharp: hsl(254.86, 67.22%, 39.29%), offset +1.3702, +0.9473, -10.7143, rank 2/8
  'csharp-net9-aot': '#3525CF', // csharp: hsl(245.6, 69.58%, 47.86%), offset -7.8872, +3.3049, -2.1429, rank 4/8
  'csharp-net10-aot': '#6841DF', // csharp: hsl(254.79, 70.86%, 56.43%), offset +1.3007, +4.5828, +6.4286, rank 6/8
  'csharp-net11-aot': '#806FDD', // csharp: hsl(249.55, 61.64%, 65%), offset -3.9438, -4.6326, +15, rank 8/8
  'rust-1.85': '#A75003', // rust: hsl(28.24, 96.03%, 33.43%), offset +9.7777, -3.972, -15, rank 1/4
  'rust-1.85-native': '#D83705', // rust: hsl(14, 95.2%, 43.43%), offset -4.4626, -4.8032, -5, rank 2/4
  'rust-1.100': '#FF4412', // rust: hsl(12.81, 100%, 53.43%), offset -5.6561, +3.8953, +5, rank 3/4
  'rust-1.100-native': '#FB6849', // rust: hsl(10.7, 95.49%, 63.43%), offset -7.7662, -4.5091, +15, rank 4/4
  'c-gcc14': '#798BB0', // c: hsl(220.23, 25.77%, 58.33%), offset +8.5607, -0.6964, -15, rank 1/3
  'c-gcc14-native': '#ABBDCB', // c: hsl(206.04, 24.11%, 73.33%), offset -5.6298, -2.362, +0.0, rank 2/3
  'c-clang': '#D9E2E9', // c: hsl(208.35, 26.76%, 88.33%), offset -3.3132, +0.2881, +15, rank 3/3
  'go-1.22': '#036789', // go: hsl(195.09, 95.98%, 27.35%), offset +3.1432, -4.015, -15, rank 1/7
  'go-1.23': '#006BA5', // go: hsl(200.92, 100%, 32.35%), offset +8.9789, +0.0063, -10, rank 2/7
  'go-1.24': '#0489BA', // go: hsl(196.13, 95.28%, 37.35%), offset +4.1894, -4.7187, -5, rank 3/7
  'go-1.25': '#0295D6', // go: hsl(198.38, 97.89%, 42.35%), offset +6.4361, -2.1087, +0.0, rank 4/7
  'go-1.26': '#02E7F0', // go: hsl(182.32, 98.68%, 47.35%), offset -9.6289, -1.3232, +5, rank 5/7
  'go-1.27': '#11A8FA', // go: hsl(201.12, 95.49%, 52.35%), offset +9.1798, -4.5094, +10, rank 6/7
  'go-1.27-pgo': '#2AE6FA', // go: hsl(185.7, 95.65%, 57.35%), offset -6.243, -4.3545, +15, rank 7/7
  'js-node24': '#F6BD1F', // js: hsl(44.2, 91.92%, 54.31%), offset -9.167, -1.2128, +0.0, rank 3/5
  'js-node20': '#C0BF08', // js: hsl(59.43, 91.91%, 39.31%), offset +6.0682, -1.222, -15, rank 1/5
  'js-node22': '#E9C106', // js: hsl(49.39, 95.03%, 46.81%), offset -3.9727, +1.8957, -7.5, rank 2/5
  'js-bun': '#FDCD3E', // js: hsl(45, 97.93%, 61.81%), offset -8.3598, +4.7993, +7.5, rank 4/5
  'js-deno': '#F7D46B', // js: hsl(45.17, 89.6%, 69.31%), offset -8.1911, -3.5301, +15, rank 5/5
};

/**
 * Pre-rename keys share the colour of the target they were renamed to.
 */
const COLOR_ALIASES: Record<string, string> = {
  ...LEGACY_KEYS, // "python" -> python-3.13, "csharp" -> csharp-net10
  rust: 'rust-1.100',
  c: 'c-gcc14',
  go: 'go-1.27',
  js: 'js-node24',
};

function brandFor(family: string): string {
  return FAMILY_BRAND[family]?.hex ?? 'var(--color-accent)';
}

function variantColor(name: string): string {
  const target = COLOR_ALIASES[name] ?? name;
  return VARIANT_COLORS[target] ?? brandFor(langMeta(target).family);
}

export function colorFor(_names: string[], name: string): string {
  if (isAvgKey(name)) {
    // The Avg series of a language uses the language's brand base colour.
    return brandFor(avgFamily(name));
  }
  return variantColor(name);
}

// --- synthetic family-average series (Avg view) ------------------------------------------------
/**
 * Avg view series key for a family: "avg:python". Never a recorded target; data layers aggregate
 * the family's runtimes.
 */
export const AVG_PREFIX = 'avg:';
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
 * "best" = the fastest runtime of each family, "avg" = one averaged series per family, "all" =
 * every target, "family:<f>" = one family's runtimes.
 */
export type RuntimeView = 'best' | 'avg' | 'all' | `family:${string}`;

const VIEW_KEY = 'qsp.runtimeView';
function initialView(): RuntimeView {
  if (typeof window === 'undefined') return 'best'; // prerender: no storage
  try {
    const v = localStorage.getItem(VIEW_KEY);
    if (v === 'latest') return 'best'; // migrated from the former "Latest per language" view
    if (v === 'best' || v === 'avg' || v === 'all' || v?.startsWith('family:'))
      return v as RuntimeView;
  } catch {
    /* no storage */
  }
  return 'best';
}
export const runtimeView = ref<RuntimeView>(initialView());
/**
 * Every language family present among `names`, in first-seen order (single-runtime families
 * included).
 */
export function allFamilies(all: string[]): string[] {
  const out: string[] = [];
  for (const n of withoutSuperseded(all)) {
    const f = langMeta(n).family;
    if (!out.includes(f)) out.push(f);
  }
  return out;
}

/**
 * Registered targets of one family, in registration order.
 */
export function familyMembers(all: string[], family: string): string[] {
  return withoutSuperseded(all).filter((n) => langMeta(n).family === family);
}

/**
 * The family's representative target for colour / fallback: its headline target, else its last
 * registered one.
 */
export function familyRepresentative(all: string[], family: string): string | null {
  const m = familyMembers(all, family);
  const heads = m.filter((n) => langMeta(n).headline);
  return heads.length ? heads[heads.length - 1] : (m[m.length - 1] ?? null);
}

/**
 * Series shown for a view, in registration order. "best" needs `bestOf` (family -> fastest target
 * for the active source); without it, or for a family it cannot score, the family's headline target
 * is used. "avg" returns one synthetic avg:<family> key per family.
 */
export function visibleLangs(
  all: string[],
  view: RuntimeView,
  bestOf?: (family: string) => string | null,
): string[] {
  const names = withoutSuperseded(all);
  if (view === 'all') return names;
  if (view === 'avg') return allFamilies(all).map(avgKey);
  if (view.startsWith('family:')) {
    const f = view.slice(7);
    const sel = names.filter((n) => langMeta(n).family === f);
    return sel.length ? sel : visibleLangs(all, 'best');
  }
  const out: string[] = [];
  for (const f of allFamilies(all)) {
    const pick = bestOf?.(f) ?? familyRepresentative(all, f);
    if (pick) out.push(pick);
  }
  return names.filter((n) => out.includes(n));
}

/**
 * Real targets behind a view (Avg -> every target), for tables / matrices / parity that look rows
 * up by target key.
 */
export function underlyingLangs(
  all: string[],
  view: RuntimeView,
  bestOf?: (family: string) => string | null,
): string[] {
  if (view === 'avg') return withoutSuperseded(all);
  return visibleLangs(all, view, bestOf);
}

/**
 * Preferred speed-up baseline for a view: the oldest mainline runtime in a single-family drill-down
 * (.NET 8, CPython 3.12).
 */
export function preferredBaseline(names: string[], view: RuntimeView): string | null {
  if (!view.startsWith('family:') || names.length < 2) return null;
  return [...names].sort(compareRuntimes)[0] ?? null;
}
