<script setup lang="ts">
import { computed, ref } from "vue";
import type { Run } from "../../metrics";
import { fmtMs, langColors, shortCommit } from "../../metrics";
import { fmtTick, linearScale, logScale, logTicks, niceTicks, polyline } from "../../chart";

const props = defineProps<{ runs: Run[] }>();

const W = 860, H = 400;
const M = { l: 58, r: 16, t: 14, b: 64 };
const plotW = W - M.l - M.r;
const plotH = H - M.t - M.b;

const yScaleMode = ref<"log" | "linear">("log");

// Languages seen across all runs (so the history scales to N languages over time).
const langs = computed(() => {
  const s = new Set<string>();
  for (const r of props.runs) for (const n of Object.keys(r.languages)) s.add(n);
  return Array.from(s);
});
const colors = computed(() => langColors(langs.value));

// Semiprime vectors that have a timing in any run, for per-vector tracking.
const vectorOptions = computed(() => {
  const s = new Set<string>();
  for (const r of props.runs) for (const l of Object.values(r.languages))
    for (const v of l.vectors) if (v.kind === "semiprime" && v.inner_ms != null) s.add(v.id);
  return Array.from(s).sort();
});

const metric = ref<string>("total"); // "total" | vector id

function value(run: Run, lang: string): number | null {
  const l = run.languages[lang];
  if (!l) return null;
  if (metric.value === "total") return l.inner_ms ?? null;
  const v = l.vectors.find((x) => x.id === metric.value);
  return v?.inner_ms ?? null;
}

const points = computed(() => {
  // [{ runIndex, label, vals: {lang: number|null} }]
  return props.runs.map((r, i) => ({
    i,
    label: shortCommit(r.git_commit) + "·v" + (r.spec_version ?? "?"),
    vals: Object.fromEntries(langs.value.map((l) => [l, value(r, l)])) as Record<string, number | null>,
  }));
});

const yMax = computed(() => {
  let m = 0;
  for (const p of points.value) for (const l of langs.value) m = Math.max(m, p.vals[l] ?? 0);
  return m || 1;
});
const yMin = computed(() => {
  let m = Number.POSITIVE_INFINITY;
  for (const p of points.value) for (const l of langs.value) { const v = p.vals[l]; if (v != null && v > 0) m = Math.min(m, v); }
  return Number.isFinite(m) ? m : 0.001;
});

const n = computed(() => Math.max(points.value.length, 1));
const x = computed(() =>
  n.value === 1
    ? () => M.l + plotW / 2
    : linearScale(0, n.value - 1, M.l + 10, W - M.r - 10),
);
const yFloor = computed(() => (yScaleMode.value === "log" ? Math.max(yMin.value / 2, 1e-4) : 0));
const y = computed(() =>
  yScaleMode.value === "log"
    ? logScale(yFloor.value, yMax.value, M.t + plotH, M.t)
    : linearScale(0, yMax.value, M.t + plotH, M.t),
);
const yTicks = computed(() => (yScaleMode.value === "log" ? logTicks(yFloor.value, yMax.value) : niceTicks(0, yMax.value, 5)));

function path(lang: string): string {
  const pts = points.value
    .filter((p) => p.vals[lang] != null)
    .map((p) => [x.value(p.i), y.value(Math.max(p.vals[lang]!, yFloor.value))] as [number, number]);
  return polyline(pts);
}

function ptsFor(lang: string) {
  return points.value.filter((p) => p.vals[lang] != null);
}

interface Tip { show: boolean; x: number; y: number; title: string; rows: string[]; }
const tip = ref<Tip>({ show: false, x: 0, y: 0, title: "", rows: [] });
function onEnter(e: MouseEvent, lang: string, label: string, v: number | null) {
  tip.value = { show: true, x: e.clientX, y: e.clientY, title: lang + " · " + label, rows: [fmtMs(v)] };
}
function onMove(e: MouseEvent) { tip.value.x = e.clientX; tip.value.y = e.clientY; }
function onLeave() { tip.value.show = false; }

const metricLabel = computed(() => (metric.value === "total" ? "total inner_ms" : metric.value + " inner_ms"));
</script>

<template>
  <div class="card">
    <div class="row" style="margin-bottom: 10px">
      <div>
        <div class="card-title">Run history — speedup over commits</div>
        <div class="card-sub" style="margin: 0">Track {{ metricLabel }} across recorded runs as the algorithm is tuned.</div>
      </div>
      <div class="spacer"></div>
      <div class="controls">
        <select v-model="metric">
          <option value="total">Total inner_ms</option>
          <option v-for="v in vectorOptions" :key="v" :value="v">{{ v }}</option>
        </select>
        <div class="control-group">
          <button :class="{ active: yScaleMode === 'log' }" @click="yScaleMode = 'log'">Log</button>
          <button :class="{ active: yScaleMode === 'linear' }" @click="yScaleMode = 'linear'">Linear</button>
        </div>
      </div>
    </div>

    <svg class="chart-svg" :viewBox="`0 0 ${W} ${H}`" @mousemove="onMove" @mouseleave="onLeave">
      <line v-for="t in yTicks" :key="'g' + t" class="grid-line" :x1="M.l" :x2="W - M.r" :y1="y(t)" :y2="y(t)" />
      <text v-for="t in yTicks" :key="'yt' + t" class="axis-text" :x="M.l - 8" :y="y(t) + 3" text-anchor="end">{{ fmtTick(t) }}</text>
      <text class="axis-title" :x="-(M.t + plotH / 2)" :y="14" transform="rotate(-90)" text-anchor="middle">inner_ms</text>
      <line class="axis-line" :x1="M.l" :x2="M.l" :y1="M.t" :y2="M.t + plotH" />
      <line class="axis-line" :x1="M.l" :x2="W - M.r" :y1="M.t + plotH" :y2="M.t + plotH" />

      <text
        v-for="p in points"
        :key="'x' + p.i"
        class="axis-text"
        :x="x(p.i)"
        :y="M.t + plotH + 14"
        text-anchor="end"
        :transform="`rotate(-35 ${x(p.i)} ${M.t + plotH + 14})`"
      >{{ p.label }}</text>

      <template v-for="lang in langs" :key="lang">
        <polyline :points="path(lang)" fill="none" :stroke="colors[lang]" stroke-width="2" stroke-linejoin="round" />
        <circle
          v-for="p in ptsFor(lang)"
          :key="lang + p.i"
          :cx="x(p.i)"
          :cy="y(Math.max(p.vals[lang]!, yFloor))"
          r="4"
          :fill="colors[lang]"
          stroke="var(--panel)"
          stroke-width="1.2"
          @mouseenter="onEnter($event, lang, p.label, p.vals[lang])"
        />
      </template>
    </svg>

    <div class="legend">
      <span v-for="l in langs" :key="l" class="legend-item"><span class="dot" :style="{ background: colors[l] }"></span> {{ l }}</span>
    </div>
    <div v-if="runs.length === 1" class="card-sub" style="margin-top: 10px">
      Only one run recorded so far. Record more with <code>core/verify.py --record</code> to see the trend.
    </div>

    <div v-if="tip.show" class="tooltip" :style="{ left: tip.x + 14 + 'px', top: tip.y + 14 + 'px' }">
      <div class="t-title">{{ tip.title }}</div>
      <div v-for="r in tip.rows" :key="r" class="t-row">{{ r }}</div>
    </div>
  </div>
</template>
