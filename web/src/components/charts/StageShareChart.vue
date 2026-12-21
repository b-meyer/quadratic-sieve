<script setup lang="ts">
import { computed, ref } from 'vue';
import type { Run, SweepDoc } from '../../metrics';
import { STAGES, STAGE_LABELS, fmtMs, langColors } from '../../metrics';
import type { Stage } from '../../metrics';
import { langLabel } from '../../runtimes';
import type { Source } from '../../sweepData';
import { activeLangs, describeTiers, samplesFor, trimSamples } from '../../sweepData';

const props = defineProps<{
  run: Run | null;
  sweep: SweepDoc | null;
  langs: string[];
  source: Source;
}>();

const STAGE_COLOR: Record<Stage, string> = {
  guards: 'var(--c6)',
  factor_base: 'var(--c3)',
  sieve: 'var(--c4)',
  gf2: 'var(--c5)',
  extract: 'var(--c2)',
};

const W = 860,
  PH = 128;
const M = { l: 124, r: 12, t: 8, b: 22 };
const colors = computed(() => langColors(props.langs));
const data = computed(() => samplesFor(props.source, props.langs, props.run, props.sweep));
const shown = computed(() => activeLangs(props.langs, data.value));

interface Seg {
  stage: Stage;
  y0: number;
  share: number;
  ms: number;
}
interface Col {
  digits: number;
  total: number;
  count: number;
  segs: Seg[];
}

const cols = computed<Record<string, Col[]>>(() => {
  const out: Record<string, Col[]> = {};
  for (const l of shown.value) {
    const by = new Map<number, { sums: Record<Stage, number>; count: number }>();
    for (const s of trimSamples(
      data.value[l],
      props.source === 'warm' ? props.sweep?.tiers : undefined,
    )) {
      if (!s.stage) continue;
      const e = by.get(s.digits) ?? {
        sums: { guards: 0, factor_base: 0, sieve: 0, gf2: 0, extract: 0 },
        count: 0,
      };
      for (const st of STAGES) e.sums[st] += s.stage[st];
      e.count++;
      by.set(s.digits, e);
    }
    out[l] = [...by.entries()]
      .sort((a, b) => a[0] - b[0])
      .map(([digits, e]) => {
        const total = STAGES.reduce((a, st) => a + e.sums[st], 0);
        let acc = 0;
        const segs = STAGES.map((st) => {
          const share = total > 0 ? e.sums[st] / total : 0;
          const seg = { stage: st, y0: acc, share, ms: e.sums[st] };
          acc += share;
          return seg;
        });
        return { digits, total, count: e.count, segs };
      });
  }
  return out;
});

const allDigits = computed(() => {
  const set = new Set<number>();
  for (const l of shown.value) for (const c of cols.value[l]) set.add(c.digits);
  // Quick bench: keep every anchor as a slot so a runtime that timed out at the top anchor still gets its ✕ slot.
  if (props.source === 'warm') for (const d of props.sweep?.anchor_digits ?? []) set.add(d);
  return [...set].sort((a, b) => a - b);
});
const slot = computed(() => (W - M.l - M.r) / Math.max(allDigits.value.length, 1));
const bx = (d: number) => M.l + allDigits.value.indexOf(d) * slot.value;
const plotH = PH - M.t - M.b;
const sy = (share: number) => M.t + plotH * (1 - share);
// First empty slot after a language's last bucket = where it hit the per-vector timeout (warm sweep only).
const ends = computed(() =>
  Object.fromEntries(
    shown.value.map((l) => {
      const last = cols.value[l].at(-1)?.digits ?? 0;
      const next = allDigits.value.find((d) => d > last);
      return [l, props.source === 'warm' && next != null ? next : null];
    }),
  ),
);
// Sparse anchor digits (Quick bench) are all labelled; a dense ladder labels every other digit.
const labelDigits = computed(() =>
  allDigits.value.length <= 16
    ? allDigits.value
    : allDigits.value.filter((d, i) => i === 0 || i === allDigits.value.length - 1 || d % 2 === 0),
);

interface Tip {
  show: boolean;
  x: number;
  y: number;
  title: string;
  rows: string[];
}
const tip = ref<Tip>({ show: false, x: 0, y: 0, title: '', rows: [] });
function onEnter(e: MouseEvent, l: string, c: Col) {
  tip.value = {
    show: true,
    x: e.clientX,
    y: e.clientY,
    title: `${langLabel(l)} · ${c.digits} digits · ${fmtMs(c.total)} total (${c.count} vec)`,
    rows: c.segs
      .slice()
      .reverse()
      .map(
        (s) =>
          `${STAGE_LABELS[s.stage].padEnd(12)} ${(s.share * 100).toFixed(1).padStart(5)}%  ${fmtMs(s.ms)}`,
      ),
  };
}
function onMove(e: MouseEvent) {
  tip.value.x = e.clientX;
  tip.value.y = e.clientY;
}
</script>

<template>
  <div class="card">
    <div class="card-title">Stage share by digit count</div>
    <div class="card-sub" style="margin-bottom: 10px">
      Each bar = 100 % of that digit count's runtime, split over the five Spec v2 stages · one panel
      per language · {{ source === 'warm' ? 'warm sweep' : 'cold conformance run' }}
      <template v-if="source === 'warm' && sweep?.tiers"
        ><br />{{ sweep.anchor_digits?.length ? 'Anchors' : 'Tiers' }}:
        {{ describeTiers(sweep.tiers)
        }}<template v-if="sweep.tiers.some((t) => t.trim)"
          >; trimmed buckets sum the middle vectors only</template
        >.</template
      >
    </div>

    <div v-if="shown.length" class="panels">
      <svg
        v-for="l in shown"
        :key="l"
        class="chart-svg"
        :viewBox="`0 0 ${W} ${PH}`"
        @mousemove="onMove"
        @mouseleave="tip.show = false"
      >
        <text
          :x="6"
          :y="M.t + plotH / 2 - 2"
          class="axis-title"
          :style="{ fill: colors[l] }"
          style="font-size: 13px"
        >
          {{ langLabel(l) }}
        </text>
        <text :x="6" :y="M.t + plotH / 2 + 13" class="axis-text">{{ cols[l].length }} buckets</text>
        <line
          v-for="p in [0, 0.5, 1]"
          :key="p"
          class="grid-line"
          :x1="M.l"
          :x2="W - M.r"
          :y1="sy(p)"
          :y2="sy(p)"
        />
        <text
          v-for="p in [0, 0.5, 1]"
          :key="'t' + p"
          class="axis-text"
          :x="M.l - 6"
          :y="sy(p) + 3"
          text-anchor="end"
        >
          {{ p * 100 }}%
        </text>
        <g v-for="c in cols[l]" :key="c.digits" @mouseenter="onEnter($event, l, c)">
          <rect
            v-for="s in c.segs"
            :key="s.stage"
            :x="bx(c.digits) + 1.5"
            :y="sy(s.y0 + s.share)"
            :width="Math.max(slot - 3, 2)"
            :height="plotH * s.share"
            :fill="STAGE_COLOR[s.stage]"
          />
          <rect :x="bx(c.digits)" :y="M.t" :width="slot" :height="plotH" fill="transparent" />
        </g>
        <text
          v-if="ends[l] != null"
          :x="bx(ends[l]!) + slot / 2"
          :y="M.t + plotH / 2 + 5"
          text-anchor="middle"
          :style="{ fill: colors[l], fontSize: '15px', fontWeight: 700 }"
        >
          <title>
            {{ langLabel(l) }} timed out at {{ sweep?.languages[l]?.cutoff_digits }}d (&gt;
            {{ sweep?.timeout_s ?? 20 }} s); higher digit counts skipped
          </title>
          ✕
        </text>
        <text
          v-for="d in labelDigits"
          :key="'d' + d"
          class="axis-text"
          :x="bx(d) + slot / 2"
          :y="PH - 7"
          text-anchor="middle"
        >
          {{ d }}
        </text>
      </svg>
      <div class="x-title axis-title">digits of N</div>
    </div>
    <div v-else class="empty">No per-stage timings recorded for this source.</div>

    <div class="legend">
      <span
        v-for="l in shown.filter((x) => ends[x] != null)"
        :key="'cut' + l"
        class="legend-item"
        style="cursor: default"
        ><b :style="{ color: colors[l] }">✕</b> {{ langLabel(l) }} timed out at
        {{ sweep?.languages[l]?.cutoff_digits }}d (&gt; {{ sweep?.timeout_s ?? 20 }} s)</span
      >
      <span v-for="s in STAGES" :key="s" class="legend-item" style="cursor: default"
        ><span class="dot" :style="{ background: STAGE_COLOR[s] }"></span>
        {{ STAGE_LABELS[s] }}</span
      >
    </div>

    <div
      v-if="tip.show"
      class="tooltip"
      :style="{ left: tip.x + 14 + 'px', top: tip.y + 14 + 'px' }"
    >
      <div class="t-title">{{ tip.title }}</div>
      <div v-for="r in tip.rows" :key="r" class="t-row" style="white-space: pre">{{ r }}</div>
    </div>
  </div>
</template>

<style scoped>
.panels {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.x-title {
  text-align: center;
  fill: var(--text-dim);
  font-size: 11px;
  color: var(--text-dim);
  font-weight: 600;
  margin-top: -4px;
}
</style>
