<script setup lang="ts">
import { computed, ref } from "vue";
import type { Run } from "../../metrics";
import { fmtMs, langColors, timedVectors } from "../../metrics";
import { fmtTick, linearScale, logScale, logTicks, niceTicks, polyline } from "../../chart";

const props = defineProps<{ run: Run; langs: string[] }>();

const W = 860, H = 400;
const M = { l: 58, r: 16, t: 14, b: 48 };
const plotW = W - M.l - M.r;
const plotH = H - M.t - M.b;

const yScaleMode = ref<"log" | "linear">("log");
const colors = computed(() => langColors(props.langs));

interface Pt { digits: number; ms: number; id: string; n: string; }

const series = computed<Record<string, Pt[]>>(() => {
  const out: Record<string, Pt[]> = {};
  for (const name of props.langs) {
    const l = props.run.languages[name];
    if (!l) continue;
    out[name] = timedVectors(l)
      .filter((v) => v.kind === "semiprime")
      .map((v) => ({ digits: v.digits!, ms: v.inner_ms!, id: v.id, n: v.n }))
      .sort((a, b) => a.digits - b.digits);
  }
  return out;
});

const digitsDomain = computed(() => {
  let lo = Number.POSITIVE_INFINITY, hi = 0;
  for (const name of props.langs) for (const p of series.value[name] ?? []) { lo = Math.min(lo, p.digits); hi = Math.max(hi, p.digits); }
  if (!Number.isFinite(lo)) { lo = 0; hi = 1; }
  if (lo === hi) { lo -= 1; hi += 1; }
  return [lo, hi] as const;
});
const msMax = computed(() => {
  let m = 0;
  for (const name of props.langs) for (const p of series.value[name] ?? []) m = Math.max(m, p.ms);
  return m || 1;
});
const msMin = computed(() => {
  let m = Number.POSITIVE_INFINITY;
  for (const name of props.langs) for (const p of series.value[name] ?? []) if (p.ms > 0) m = Math.min(m, p.ms);
  return Number.isFinite(m) ? m : 0.001;
});

const x = computed(() => linearScale(digitsDomain.value[0], digitsDomain.value[1], M.l, W - M.r));
const yFloor = computed(() => (yScaleMode.value === "log" ? Math.max(msMin.value / 2, 1e-4) : 0));
const y = computed(() =>
  yScaleMode.value === "log"
    ? logScale(yFloor.value, msMax.value, M.t + plotH, M.t)
    : linearScale(0, msMax.value, M.t + plotH, M.t),
);
const yTicks = computed(() => (yScaleMode.value === "log" ? logTicks(yFloor.value, msMax.value) : niceTicks(0, msMax.value, 5)));
const xTicks = computed(() => niceTicks(digitsDomain.value[0], digitsDomain.value[1], 6).filter((t) => Number.isInteger(t)));

function path(name: string): string {
  return polyline((series.value[name] ?? []).map((p) => [x.value(p.digits), y.value(Math.max(p.ms, yFloor.value))]));
}

interface Tip { show: boolean; x: number; y: number; title: string; rows: string[]; }
const tip = ref<Tip>({ show: false, x: 0, y: 0, title: "", rows: [] });
function onEnter(e: MouseEvent, name: string, p: Pt) {
  tip.value = { show: true, x: e.clientX, y: e.clientY, title: name + " · " + p.id, rows: [`digits: ${p.digits}`, `time: ${fmtMs(p.ms)}`] };
}
function onMove(e: MouseEvent) { tip.value.x = e.clientX; tip.value.y = e.clientY; }
function onLeave() { tip.value.show = false; }

const hasData = computed(() => props.langs.some((n) => (series.value[n] ?? []).length));
</script>

<template>
  <div class="card">
    <div class="row" style="margin-bottom: 10px">
      <div>
        <div class="card-title">Scaling: factoring time vs digit count</div>
        <div class="card-sub" style="margin: 0">One series per language over semiprime size (digits of N).</div>
      </div>
      <div class="spacer"></div>
      <div class="control-group">
        <button :class="{ active: yScaleMode === 'log' }" @click="yScaleMode = 'log'">Log</button>
        <button :class="{ active: yScaleMode === 'linear' }" @click="yScaleMode = 'linear'">Linear</button>
      </div>
    </div>

    <svg v-if="hasData" class="chart-svg" :viewBox="`0 0 ${W} ${H}`" @mousemove="onMove" @mouseleave="onLeave">
      <line v-for="t in yTicks" :key="'g' + t" class="grid-line" :x1="M.l" :x2="W - M.r" :y1="y(t)" :y2="y(t)" />
      <text v-for="t in yTicks" :key="'yt' + t" class="axis-text" :x="M.l - 8" :y="y(t) + 3" text-anchor="end">{{ fmtTick(t) }}</text>
      <text v-for="t in xTicks" :key="'xt' + t" class="axis-text" :x="x(t)" :y="M.t + plotH + 18" text-anchor="middle">{{ t }}</text>
      <text class="axis-title" :x="M.l + plotW / 2" :y="H - 6" text-anchor="middle">digits of N</text>
      <text class="axis-title" :x="-(M.t + plotH / 2)" :y="14" transform="rotate(-90)" text-anchor="middle">inner_ms</text>
      <line class="axis-line" :x1="M.l" :x2="M.l" :y1="M.t" :y2="M.t + plotH" />
      <line class="axis-line" :x1="M.l" :x2="W - M.r" :y1="M.t + plotH" :y2="M.t + plotH" />

      <template v-for="name in langs" :key="name">
        <polyline :points="path(name)" fill="none" :stroke="colors[name]" stroke-width="2" stroke-linejoin="round" />
        <circle
          v-for="p in series[name]"
          :key="name + p.id"
          :cx="x(p.digits)"
          :cy="y(Math.max(p.ms, yFloor))"
          r="3.5"
          :fill="colors[name]"
          stroke="var(--panel)"
          stroke-width="1.2"
          @mouseenter="onEnter($event, name, p)"
        />
      </template>
    </svg>
    <div v-else class="empty">No semiprime timings recorded.</div>

    <div class="legend">
      <span v-for="l in langs" :key="l" class="legend-item"><span class="dot" :style="{ background: colors[l] }"></span> {{ l }}</span>
    </div>

    <div v-if="tip.show" class="tooltip" :style="{ left: tip.x + 14 + 'px', top: tip.y + 14 + 'px' }">
      <div class="t-title">{{ tip.title }}</div>
      <div v-for="r in tip.rows" :key="r" class="t-row">{{ r }}</div>
    </div>
  </div>
</template>
