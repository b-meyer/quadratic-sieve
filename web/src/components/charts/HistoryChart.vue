<script setup lang="ts">
import { computed, ref } from 'vue';
import { linearScale, logScale, logTicks, niceTicks, polyline } from '../../chart';
import type { Run } from '../../metrics';
import { fmtMs, langColors, shortCommit } from '../../metrics';
import type { RuntimeView } from '../../runtimes';
import {
  LEGACY_KEYS,
  avgKey,
  colorFor,
  compareRuntimes,
  familyLabel,
  familyMembers,
  langLabel,
  langMeta,
  runtimeView,
  visibleLangs,
} from '../../runtimes';
import { fmtTimeTick, timeUnit } from '../../units';

const props = defineProps<{
  runs: Run[];
  /**
   * Runtime view to follow (Home passes its local view); defaults to the global runtime view.
   */
  view?: RuntimeView;
}>();
const activeView = computed<RuntimeView>(() => props.view ?? runtimeView.value);

const W = 860,
  H = 400;
const M = { l: 58, r: 16, t: 14, b: 64 };
const plotW = W - M.l - M.r;
const plotH = H - M.t - M.b;

const yScaleMode = ref<'log' | 'linear'>('log');

// History series follow the runtime view switch (src/runtimes.ts):
//  - latest: one series per language family, each run contributing its headline target (legacy "csharp" runs
//    continue the C# line, so the v1 -> v2 timeline stays unbroken);
//  - all / family:<f>: one series per runtime target. Legacy "csharp" runs ran .NET 10 and legacy "python" runs ran
//    system CPython 3.13, so they extend the "csharp-net10" / "python-3.13" series instead of starting separate ones.
const LEGACY_ALIAS: Record<string, string> = LEGACY_KEYS;
// Best and Avg both draw one series per family; Best follows the family's headline target, Avg averages its runtimes.
const familyMode = computed(() => activeView.value === 'best' || activeView.value === 'avg');
const avgMode = computed(() => activeView.value === 'avg');

function seriesOf(name: string): string {
  return familyMode.value ? 'family:' + langMeta(name).family : (LEGACY_ALIAS[name] ?? name);
}

/**
 * Series key -> the run's target that feeds it (headline target per family in latest mode).
 */
function targetsFor(run: Run): Record<string, string> {
  const names = Object.keys(run.languages);
  const pick = familyMode.value ? visibleLangs(names, 'best') : names;
  const out: Record<string, string> = {};
  for (const n of pick) out[seriesOf(n)] = n;
  return out;
}

const langs = computed(() => {
  const s: string[] = [];
  for (const r of props.runs)
    for (const k of Object.keys(targetsFor(r))) if (!s.includes(k)) s.push(k);
  // Family first-seen order, then runtime version (.NET 8 -> 11, CPython 3.12 -> 3.14, then PyPy) within a family.
  const fam = (k: string) => (k.startsWith('family:') ? k.slice(7) : langMeta(k).family);
  const famOrder = [...new Set(s.map(fam))];
  s.sort(
    (p, q) =>
      famOrder.indexOf(fam(p)) - famOrder.indexOf(fam(q)) ||
      (p.startsWith('family:') || q.startsWith('family:') ? 0 : compareRuntimes(p, q)),
  );
  const view = activeView.value;
  if (view.startsWith('family:')) return s.filter((k) => fam(k) === view.slice(7));
  return s;
});

/**
 * Colour / label of a series: a family series takes its newest headline target's colour.
 */
const newestTarget = computed(() => {
  const out: Record<string, string> = {};
  for (const r of props.runs) for (const [k, n] of Object.entries(targetsFor(r))) out[k] = n;
  return out;
});
const colors = computed(() => {
  const targets = langs.value.map((k) => newestTarget.value[k] ?? k);
  const c = langColors(targets);
  // In Avg view each family series is the family's average, coloured with its brand base colour.
  return Object.fromEntries(
    langs.value.map((k) => [
      k,
      avgMode.value && k.startsWith('family:')
        ? colorFor([], avgKey(k.slice(7)))
        : c[newestTarget.value[k] ?? k],
    ]),
  );
});
function seriesLabel(k: string): string {
  if (!k.startsWith('family:')) return langLabel(k);
  const f = k.slice(7);
  const n = Math.max(
    0,
    ...props.runs.map((r) => familyMembers(Object.keys(r.languages), f).length),
  );
  return familyLabel(f) + (avgMode.value && n > 1 ? ' (avg)' : '');
}

// Semiprime vectors that have a timing in any run, for per-vector tracking.
const vectorOptions = computed(() => {
  const s = new Set<string>();
  for (const r of props.runs)
    for (const l of Object.values(r.languages))
      for (const v of l.vectors) if (v.kind === 'semiprime' && v.inner_ms != null) s.add(v.id);
  return Array.from(s).sort();
});

const metric = ref<string>('total'); // "total" | vector id

function targetValue(run: Run, target: string): number | null {
  const l = run.languages[target];
  if (!l) return null;
  if (metric.value === 'total') return l.inner_ms ?? null;
  const v = l.vectors.find((x) => x.id === metric.value);
  return v?.inner_ms ?? null;
}

function value(run: Run, series: string): number | null {
  if (avgMode.value && series.startsWith('family:')) {
    const members = familyMembers(Object.keys(run.languages), series.slice(7));
    const vals = members
      .map((m) => targetValue(run, LEGACY_ALIAS[m] ?? m) ?? targetValue(run, m))
      .filter((v): v is number => v != null && v > 0);
    // Legacy runs keyed "python" / "csharp": familyMembers drops them when modern targets exist, so fall back to the alias.
    if (!vals.length) {
      for (const [legacy, modern] of Object.entries(LEGACY_ALIAS))
        if (langMeta(modern).family === series.slice(7)) {
          const v = targetValue(run, legacy);
          if (v != null && v > 0) vals.push(v);
        }
    }
    return vals.length ? vals.reduce((a, v) => a + v, 0) / vals.length : null;
  }
  const target = targetsFor(run)[series];
  return target ? targetValue(run, target) : null;
}

const points = computed(() => {
  // [{ runIndex, label, vals: {lang: number|null} }]
  return props.runs.map((r, i) => ({
    i,
    label: shortCommit(r.git_commit) + '·v' + (r.spec_version ?? '?'),
    vals: Object.fromEntries(langs.value.map((l) => [l, value(r, l)])) as Record<
      string,
      number | null
    >,
  }));
});

const yMax = computed(() => {
  let m = 0;
  for (const p of points.value) for (const l of langs.value) m = Math.max(m, p.vals[l] ?? 0);
  return m || 1;
});
const yMin = computed(() => {
  let m = Number.POSITIVE_INFINITY;
  for (const p of points.value)
    for (const l of langs.value) {
      const v = p.vals[l];
      if (v != null && v > 0) m = Math.min(m, v);
    }
  return Number.isFinite(m) ? m : 0.001;
});

const n = computed(() => Math.max(points.value.length, 1));
const x = computed(() =>
  n.value === 1 ? () => M.l + plotW / 2 : linearScale(0, n.value - 1, M.l + 10, W - M.r - 10),
);
const yFloor = computed(() => (yScaleMode.value === 'log' ? Math.max(yMin.value / 2, 1e-4) : 0));
const y = computed(() =>
  yScaleMode.value === 'log'
    ? logScale(yFloor.value, yMax.value, M.t + plotH, M.t)
    : linearScale(0, yMax.value, M.t + plotH, M.t),
);
// Keep ticks inside the plotted range (out-of-range log ticks used to spill over the x labels / the card above).
const yTicks = computed(() =>
  yScaleMode.value === 'log'
    ? logTicks(yFloor.value, yMax.value).filter(
        (t) => t >= yFloor.value * 0.999 && t <= yMax.value * 1.001,
      )
    : niceTicks(0, yMax.value, 5),
);

function path(lang: string): string {
  const pts = points.value
    .filter((p) => p.vals[lang] != null)
    .map((p) => [x.value(p.i), y.value(Math.max(p.vals[lang]!, yFloor.value))] as [number, number]);
  return polyline(pts);
}

function ptsFor(lang: string) {
  return points.value.filter((p) => p.vals[lang] != null);
}

interface Tip {
  show: boolean;
  x: number;
  y: number;
  title: string;
  rows: string[];
}
const tip = ref<Tip>({ show: false, x: 0, y: 0, title: '', rows: [] });
function onEnter(e: MouseEvent, lang: string, label: string, v: number | null, i: number) {
  const target = targetsFor(props.runs[i])[lang];
  const via =
    target && langLabel(target) !== seriesLabel(lang)
      ? ' (' + langLabel(target) + (target in LEGACY_KEYS ? ', legacy key' : '') + ')'
      : '';
  tip.value = {
    show: true,
    x: e.clientX,
    y: e.clientY,
    title: seriesLabel(lang) + via + ' · ' + label,
    rows: [fmtMs(v)],
  };
}
function onMove(e: MouseEvent) {
  tip.value.x = e.clientX;
  tip.value.y = e.clientY;
}
function onLeave() {
  tip.value.show = false;
}

const metricLabel = computed(() =>
  metric.value === 'total' ? 'total inner time' : metric.value + ' inner time',
);
</script>

<template>
  <div>
    <div class="mb-10 flex flex-wrap items-center gap-12">
      <div>
        <div class="text-16 mb-2 font-semibold">Run history — speedup over commits</div>
        <div class="text-13 text-dim m-0">
          Track {{ metricLabel }} across recorded runs as the algorithm is tuned.
        </div>
      </div>
      <div class="flex-auto"></div>
      <div class="flex flex-wrap items-center gap-8">
        <select v-model="metric">
          <option value="total">Total inner time</option>
          <option v-for="v in vectorOptions" :key="v" :value="v">{{ v }}</option>
        </select>
        <div class="seg">
          <button
            class="btn"
            :class="{ 'btn-active': yScaleMode === 'log' }"
            @click="yScaleMode = 'log'"
          >
            Log
          </button>
          <button
            class="btn"
            :class="{ 'btn-active': yScaleMode === 'linear' }"
            @click="yScaleMode = 'linear'"
          >
            Linear
          </button>
        </div>
      </div>
    </div>

    <svg
      class="block h-auto w-full overflow-visible"
      :viewBox="`0 0 ${W} ${H}`"
      @mousemove="onMove"
      @mouseleave="onLeave"
    >
      <g class="stroke-grid stroke-1">
        <line v-for="t in yTicks" :key="'g' + t" :x1="M.l" :x2="W - M.r" :y1="y(t)" :y2="y(t)" />
      </g>
      <g class="fill-faint font-mono text-[10.5px]">
        <text v-for="t in yTicks" :key="'yt' + t" :x="M.l - 8" :y="y(t) + 3" text-anchor="end">
          {{ fmtTimeTick(t) }}
        </text>
        <text
          v-for="p in points"
          :key="'x' + p.i"
          :x="x(p.i)"
          :y="M.t + plotH + 14"
          text-anchor="end"
          :transform="`rotate(-35 ${x(p.i)} ${M.t + plotH + 14})`"
        >
          {{ p.label }}
        </text>
      </g>
      <text
        class="fill-dim text-11 font-semibold"
        :x="-(M.t + plotH / 2)"
        :y="14"
        transform="rotate(-90)"
        text-anchor="middle"
      >
        inner time ({{ timeUnit }})
      </text>
      <g class="stroke-line stroke-1">
        <line :x1="M.l" :x2="M.l" :y1="M.t" :y2="M.t + plotH" />
        <line :x1="M.l" :x2="W - M.r" :y1="M.t + plotH" :y2="M.t + plotH" />
      </g>

      <template v-for="lang in langs" :key="lang">
        <polyline
          :points="path(lang)"
          fill="none"
          :stroke="colors[lang]"
          stroke-width="2"
          stroke-linejoin="round"
        />
        <circle
          v-for="p in ptsFor(lang)"
          :key="lang + p.i"
          :cx="x(p.i)"
          :cy="y(Math.max(p.vals[lang]!, yFloor))"
          r="4"
          :fill="colors[lang]"
          stroke="var(--color-panel)"
          stroke-width="1.2"
          @mouseenter="onEnter($event, lang, p.label, p.vals[lang], p.i)"
        />
      </template>
    </svg>

    <div
      class="text-12 text-dim mt-10 flex flex-wrap gap-14 select-none *:inline-flex *:cursor-pointer *:items-center *:gap-6"
    >
      <span v-for="l in langs" :key="l"
        ><span class="inline-block size-9 rounded-full" :style="{ background: colors[l] }"></span>
        {{ seriesLabel(l) }}</span
      >
    </div>
    <div v-if="runs.length === 1" class="text-13 text-dim mt-10 mb-16">
      Only one run recorded so far. Record more with <code>core/verify.py --record</code> to see the
      trend.
    </div>

    <div
      v-if="tip.show"
      class="rounded-control border-line bg-elev-2 text-12 shadow-pop pointer-events-none fixed z-50 max-w-280 border px-10 py-8"
      :style="{ left: tip.x + 14 + 'px', top: tip.y + 14 + 'px' }"
    >
      <div class="mb-2 font-[650]">{{ tip.title }}</div>
      <div v-for="r in tip.rows" :key="r" class="text-dim font-mono">{{ r }}</div>
    </div>
  </div>
</template>
