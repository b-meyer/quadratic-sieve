<script setup lang="ts">
import { computed, ref } from "vue";
import type { Run } from "../../metrics";
import { fmtMs, langColors, nLabel } from "../../metrics";
import { fmtTick, linearScale, logScale, logTicks, niceTicks } from "../../chart";

const props = defineProps<{ run: Run; langs: string[] }>();

const W = 860, H = 400;
const M = { l: 58, r: 16, t: 14, b: 104 };
const plotW = W - M.l - M.r;
const plotH = H - M.t - M.b;

const scaleMode = ref<"log" | "linear">("log");
const colors = computed(() => langColors(props.langs));

interface Group { id: string; n: string; digits: number | null; vals: Record<string, number | null>; }

const kindFilter = ref<string>("all");
const tierFilter = ref<string>("all");

const allKinds = computed(() => {
  const s = new Set<string>();
  for (const l of props.langs) for (const v of props.run.languages[l]?.vectors ?? []) if (v.inner_ms != null) s.add(v.kind);
  return ["all", ...Array.from(s)];
});
const allTiers = computed(() => {
  const s = new Set<string>();
  for (const l of props.langs) for (const v of props.run.languages[l]?.vectors ?? []) if (v.inner_ms != null) s.add(v.tier);
  return ["all", ...Array.from(s)];
});

const groups = computed<Group[]>(() => {
  const byId = new Map<string, Group>();
  for (const name of props.langs) {
    for (const v of props.run.languages[name]?.vectors ?? []) {
      if (v.inner_ms == null) continue;
      if (kindFilter.value !== "all" && v.kind !== kindFilter.value) continue;
      if (tierFilter.value !== "all" && v.tier !== tierFilter.value) continue;
      let g = byId.get(v.id);
      if (!g) { g = { id: v.id, n: v.n, digits: v.digits, vals: {} }; byId.set(v.id, g); }
      g.vals[name] = v.inner_ms;
    }
  }
  return Array.from(byId.values()).sort((a, b) => (a.digits ?? 0) - (b.digits ?? 0) || a.id.localeCompare(b.id));
});

const maxVal = computed(() => {
  let m = 0;
  for (const g of groups.value) for (const l of props.langs) m = Math.max(m, g.vals[l] ?? 0);
  return m || 1;
});
const minVal = computed(() => {
  let m = Number.POSITIVE_INFINITY;
  for (const g of groups.value) for (const l of props.langs) { const v = g.vals[l]; if (v != null && v > 0) m = Math.min(m, v); }
  return Number.isFinite(m) ? m : 0.001;
});

const yFloor = computed(() => (scaleMode.value === "log" ? Math.max(minVal.value / 2, 1e-4) : 0));
const y = computed(() =>
  scaleMode.value === "log"
    ? logScale(yFloor.value, maxVal.value, M.t + plotH, M.t)
    : linearScale(0, maxVal.value, M.t + plotH, M.t),
);
const yTicks = computed(() => (scaleMode.value === "log" ? logTicks(yFloor.value, maxVal.value) : niceTicks(0, maxVal.value, 5)));

const groupW = computed(() => plotW / Math.max(groups.value.length, 1));
const barW = computed(() => Math.max(2, (groupW.value * 0.78) / Math.max(props.langs.length, 1)));

interface Tip { show: boolean; x: number; y: number; title: string; rows: string[]; }
const tip = ref<Tip>({ show: false, x: 0, y: 0, title: "", rows: [] });
function onEnter(e: MouseEvent, g: Group) {
  tip.value = {
    show: true, x: e.clientX, y: e.clientY,
    title: g.id + (g.digits != null ? `  (${g.digits}d)` : ""),
    rows: props.langs.filter((l) => g.vals[l] != null).map((l) => `${l}: ${fmtMs(g.vals[l])}`),
  };
}
function onMove(e: MouseEvent) { tip.value.x = e.clientX; tip.value.y = e.clientY; }
function onLeave() { tip.value.show = false; }
</script>

<template>
  <div class="card">
    <div class="row" style="margin-bottom: 10px">
      <div>
        <div class="card-title">Per-vector timing across languages</div>
        <div class="card-sub" style="margin: 0">Inner factoring time (elapsed_ms) per vector, grouped by language.</div>
      </div>
      <div class="spacer"></div>
      <div class="controls">
        <select v-model="tierFilter"><option v-for="t in allTiers" :key="t" :value="t">{{ t === "all" ? "All tiers" : t }}</option></select>
        <select v-model="kindFilter"><option v-for="k in allKinds" :key="k" :value="k">{{ k === "all" ? "All kinds" : k }}</option></select>
        <div class="control-group">
          <button :class="{ active: scaleMode === 'log' }" @click="scaleMode = 'log'">Log</button>
          <button :class="{ active: scaleMode === 'linear' }" @click="scaleMode = 'linear'">Linear</button>
        </div>
      </div>
    </div>

    <svg v-if="groups.length" class="chart-svg" :viewBox="`0 0 ${W} ${H}`" @mousemove="onMove" @mouseleave="onLeave">
      <line v-for="t in yTicks" :key="'g' + t" class="grid-line" :x1="M.l" :x2="W - M.r" :y1="y(t)" :y2="y(t)" />
      <text v-for="t in yTicks" :key="'yt' + t" class="axis-text" :x="M.l - 8" :y="y(t) + 3" text-anchor="end">{{ fmtTick(t) }}</text>
      <text class="axis-title" :x="-(M.t + plotH / 2)" :y="14" transform="rotate(-90)" text-anchor="middle">inner_ms</text>
      <line class="axis-line" :x1="M.l" :x2="M.l" :y1="M.t" :y2="M.t + plotH" />
      <line class="axis-line" :x1="M.l" :x2="W - M.r" :y1="M.t + plotH" :y2="M.t + plotH" />

      <g v-for="(g, gi) in groups" :key="g.id" @mouseenter="onEnter($event, g)">
        <rect :x="M.l + gi * groupW" :y="M.t" :width="groupW" :height="plotH" fill="transparent" />
        <template v-for="(l, li) in langs" :key="l">
          <rect
            v-if="g.vals[l] != null"
            :x="M.l + gi * groupW + groupW * 0.11 + li * barW"
            :y="y(Math.max(g.vals[l]!, yFloor))"
            :width="barW - 1"
            :height="Math.max(0, M.t + plotH - y(Math.max(g.vals[l]!, yFloor)))"
            :fill="colors[l]"
            rx="1.5"
          />
        </template>
        <text
          class="axis-text"
          :x="M.l + gi * groupW + groupW / 2"
          :y="M.t + plotH + 12"
          text-anchor="end"
          :transform="`rotate(-55 ${M.l + gi * groupW + groupW / 2} ${M.t + plotH + 12})`"
        >{{ nLabel(g.n) }}</text>
      </g>
    </svg>
    <div v-else class="empty">No timed vectors for this filter.</div>

    <div class="legend">
      <span v-for="l in langs" :key="l" class="legend-item"><span class="dot" :style="{ background: colors[l] }"></span> {{ l }}</span>
    </div>

    <div v-if="tip.show" class="tooltip" :style="{ left: tip.x + 14 + 'px', top: tip.y + 14 + 'px' }">
      <div class="t-title">{{ tip.title }}</div>
      <div v-for="r in tip.rows" :key="r" class="t-row">{{ r }}</div>
    </div>
  </div>
</template>
