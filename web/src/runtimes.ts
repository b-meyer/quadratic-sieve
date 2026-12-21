// Language-family / runtime metadata (core/langs.json -> metrics/runs.json + metrics/sweep.json).
// A "target" is one registered CLI (e.g. "csharp-net11"); several targets of one language share a family.
// Older recorded runs are keyed "python" / "csharp" (mostly without metadata), so everything is inferred from the key.
import { computed, ref, shallowRef } from 'vue';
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

// --- colours: one hue family per language, one shade per variant ------------------------------
// Each language family owns a hue (FAMILY_HUES below); styles/palette.css holds the theme-specific lightness /
// chroma endpoints of each family's ramp (--fam-<family>-l-lo/-hi, --fam-<family>-c-lo/-hi). A family's headline target gets the
// family's signature shade (mid lightness, base hue); its other variants are spread over the
// family's lightness ramp, alternating lighter / darker with a small analogous hue micro-shift, so
// neighbours in registration order stay distinct. Shades are derived from the registered members of
// the family, so added variants (c-simd, go-mt, ...) or removed ones (c-musl, ...) are re-spaced
// automatically instead of falling back to a shared or gray colour. Colours are CSS expressions, so
// they follow the light / dark theme without redraw logic.
interface FamilyHue {
  key: string;
  hue: number;
}
/**
 * Hue families: C blue ~255, Rust orange ~38, C# violet ~300, Go teal ~192, JavaScript gold ~80,
 * Python green ~145.
 */
const FAMILY_HUES: Record<string, FamilyHue> = {
  c: { key: 'c', hue: 255 },
  rust: { key: 'rust', hue: 38 },
  csharp: { key: 'csharp', hue: 300 },
  go: { key: 'go', hue: 192 },
  js: { key: 'js', hue: 80 },
  python: { key: 'python', hue: 145 },
};
/**
 * Spare hues for language families not listed above (e.g. C++, Java), picked by a stable hash of
 * the family name.
 */
const SPARE_HUES = [340, 120, 10, 225, 70, 165];

function familyHue(family: string): FamilyHue {
  const known = FAMILY_HUES[family];
  if (known) return known;
  let h = 0;
  for (const ch of family) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return { key: 'x', hue: SPARE_HUES[h % SPARE_HUES.length] };
}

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

const fmt = (x: number, d = 3) => Number(x.toFixed(d)).toString();

/**
 * Max analogous hue micro-shift (degrees) at the ends of a family's ramp.
 */
const HUE_MICRO_SHIFT = 18;

/**
 * CSS colour for ramp position t in [0, 1] (0 = dark end, 1 = light end) of a family; null t =
 * signature shade.
 */
function shadeCss(fam: FamilyHue, t: number | null): string {
  const k = fam.key;
  if (t == null) return 'oklch(var(--fam-l-mid) var(--fam-c-mid) ' + fam.hue + ')';
  const L =
    'calc(var(--fam-' +
    k +
    '-l-lo) + (var(--fam-' +
    k +
    '-l-hi) - var(--fam-' +
    k +
    '-l-lo)) * ' +
    fmt(t) +
    ')';
  const C =
    'calc(var(--fam-' +
    k +
    '-c-lo) + (var(--fam-' +
    k +
    '-c-hi) - var(--fam-' +
    k +
    '-c-lo)) * ' +
    fmt(t) +
    ')';
  const hueShift = (t - 0.5) * 2 * HUE_MICRO_SHIFT;
  return 'oklch(' + L + ' ' + C + ' ' + fmt(fam.hue + hueShift, 1) + ')';
}

/**
 * Ramp positions for the m non-headline variants: alternate the light side and the dark side of the
 * signature shade, stepping outward, so consecutive variants differ strongly in lightness.
 */
function variantSlots(m: number): number[] {
  const light = Math.ceil(m / 2),
    dark = Math.floor(m / 2);
  const side = (count: number, near: number, far: number) =>
    Array.from({ length: count }, (_, j) =>
      count === 1 ? (near + far) / 2 : near + ((far - near) * j) / (count - 1),
    );
  const L = side(light, 0.72, 1),
    D = side(dark, 0.28, 0);
  return Array.from({ length: m }, (_, i) => (i % 2 === 0 ? L[i >> 1] : D[i >> 1]));
}

function shadeFor(known: string[], name: string): string {
  const target = COLOR_ALIASES[name] ?? name;
  const family = langMeta(target).family;
  const members = familyMembers(known, family).map((n) => COLOR_ALIASES[n] ?? n);
  const uniq = [...new Set(members)];
  if (!uniq.includes(target)) uniq.push(target);
  const rep = familyRepresentative(known, family);
  const headline = rep ? (COLOR_ALIASES[rep] ?? rep) : uniq[uniq.length - 1];
  const fam = familyHue(family);
  if (target === headline || uniq.length <= 1) return shadeCss(fam, null);
  const others = uniq.filter((n) => n !== headline);
  const slots = variantSlots(others.length);
  return shadeCss(fam, slots[Math.max(0, others.indexOf(target))]);
}

export function colorFor(names: string[], name: string): string {
  const known = [
    ...new Set([...Object.keys(registry.value), ...names.filter((n) => !isAvgKey(n))]),
  ];
  if (isAvgKey(name)) {
    const family = avgFamily(name);
    const rep = familyRepresentative(known, family);
    if (rep) return shadeFor(known, rep);
    return shadeCss(familyHue(family), null);
  }
  return shadeFor(known, name);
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
export function setRuntimeView(v: RuntimeView): void {
  runtimeView.value = v;
  if (typeof window === 'undefined') return;
  try {
    localStorage.setItem(VIEW_KEY, v);
  } catch {
    /* no storage */
  }
}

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

export const isDrillDown = computed(() => runtimeView.value.startsWith('family:'));
