<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import type { Run, Stage, SweepDoc } from '../metrics';
import { STAGES, STAGE_LABELS, langColors } from '../metrics';
import { langLabel } from '../runtimes';
import type { Sample, Source } from '../sweepData';
import { samplesFor, trimSamples } from '../sweepData';
import { fmtAuto } from '../units';

const props = defineProps<{
  run: Run | null;
  sweep: SweepDoc | null;
  langs: string[];
  source: Source;
  /**
   * Hide the digit-slice toggle and lock it to "All digits" (Home, non-Detailed mode).
   */
  hideControls?: boolean;
}>();

// One colour per spec stage, from the shared chart palette.
const STAGE_COLOR: Record<Stage, string> = {
  guards: 'var(--c6)',
  factor_base: 'var(--c3)',
  sieve: 'var(--c4)',
  gf2: 'var(--c5)',
  extract: 'var(--c2)',
};

type Slice = 'all' | number;
const picked = ref<Slice | null>(null);

const data = computed(() => samplesFor(props.source, props.langs, props.run, props.sweep));
const tiers = computed(() => (props.source === 'warm' ? props.sweep?.tiers : undefined));
const colors = computed(() => langColors(props.langs));

const digitsPresent = computed(() => {
  const set = new Set<number>();
  for (const l of props.langs) for (const s of data.value[l] ?? []) if (s.stage) set.add(s.digits);
  return [...set].sort((a, b) => a - b);
});
const anchors = computed(() => {
  const ds = digitsPresent.value;
  if (props.source === 'warm' && props.sweep?.mode === 'quick') {
    const qa = props.sweep.anchor_digits ?? [];
    return [...new Set((qa.length ? qa : ds).filter((d) => ds.includes(d)))].sort((a, b) => a - b);
  }
  const pref = [39, 45, 48].filter((d) => ds.includes(d));
  return pref.length === 3 ? pref : ds.slice(-3);
});
const slices = computed<{ id: Slice; label: string }[]>(() => [
  {
    id: 'all',
    label: props.source === 'warm' && props.sweep?.mode === 'quick' ? 'All anchors' : 'All digits',
  },
  ...anchors.value.map((d) => ({ id: d as Slice, label: d + 'd' })),
]);
const slice = computed<Slice>(() =>
  !props.hideControls && picked.value != null && slices.value.some((s) => s.id === picked.value)
    ? picked.value
    : 'all',
);
// Leaving Detailed mode on Home: snap back to "All digits".
watch(
  () => props.hideControls,
  (hidden) => {
    if (hidden) picked.value = null;
  },
);
watch([() => props.source, () => props.sweep], () => {
  picked.value = null;
});

interface Row {
  lang: string;
  total: number;
  inner: number;
  vectors: number;
  stages: { stage: Stage; ms: number; pct: number }[];
}

const rows = computed<Row[]>(() => {
  const sl = slice.value;
  return props.langs
    .map((l) => {
      let ss: Sample[] = (data.value[l] ?? []).filter(
        (s) => s.stage && (sl === 'all' || s.digits === sl),
      );
      if (props.source === 'warm') ss = trimSamples(ss, tiers.value);
      const sums = STAGES.map((st) => ({
        stage: st,
        ms: ss.reduce((a, s) => a + (s.stage![st] ?? 0), 0),
      }));
      const total = sums.reduce((a, s) => a + s.ms, 0);
      return {
        lang: l,
        total,
        inner: ss.reduce((a, s) => a + s.inner, 0),
        vectors: ss.length,
        stages: sums.map((s) => ({ ...s, pct: total > 0 ? (s.ms / total) * 100 : 0 })),
      };
    })
    .filter((r) => r.vectors > 0)
    .sort((a, b) => a.total - b.total);
});

function pct(p: number): string {
  return p >= 10 ? p.toFixed(0) + '%' : p >= 0.1 ? p.toFixed(1) + '%' : p > 0 ? '<0.1%' : '0%';
}
function bottleneck(r: Row): Stage {
  return r.stages.reduce((a, s) => (s.pct > a.pct ? s : a), r.stages[0]).stage;
}
function tip(r: Row): string {
  return [
    langLabel(r.lang) +
      ' · ' +
      (slice.value === 'all' ? 'all digits' : slice.value + 'd') +
      ' · ' +
      r.vectors +
      ' vectors · Σ stages ' +
      fmtAuto(r.total),
  ]
    .concat(
      r.stages.map(
        (s) =>
          STAGE_LABELS[s.stage].padEnd(12) +
          ' ' +
          fmtAuto(s.ms).padStart(9) +
          '  ' +
          s.pct.toFixed(1).padStart(5) +
          '%',
      ),
    )
    .join('\n');
}
function segTip(r: Row, s: Row['stages'][number]): string {
  return (
    langLabel(r.lang) +
    ' · ' +
    STAGE_LABELS[s.stage] +
    ': ' +
    fmtAuto(s.ms) +
    ' = ' +
    s.pct.toFixed(1) +
    '% of ' +
    fmtAuto(r.total)
  );
}
// Full-width Timings tab: fewer rows get taller bars and more breathing room (1 row ~ 56px bars), easing down to
// compact 22px bars at 11+ rows, so 1-4 runtime views don't look thin.
const rowScale = computed(() => {
  const n = Math.max(1, rows.value.length);
  const t = Math.min(1, Math.max(0, (n - 1) / 10));
  const ease = t * t * (3 - 2 * t);
  const h = 56 - ease * 34;
  return {
    '--st-bar-h': h.toFixed(1) + 'px',
    '--st-gap': (18 - ease * 9).toFixed(1) + 'px',
    '--st-font': (14.5 - ease * 2).toFixed(1) + 'px',
    '--st-in-font': (12.5 - ease * 2).toFixed(1) + 'px',
  };
});

const sliceText = computed(() =>
  slice.value === 'all'
    ? 'summed over every solved vector'
    : 'summed over the ' + slice.value + '-digit vectors',
);
</script>

<template>
  <div class="card stages">
    <div class="st-head">
      <div>
        <div class="card-title">Where time goes</div>
        <div v-if="hideControls" class="card-sub" style="margin: 0">
          Share of time spent in each stage, fastest to slowest
        </div>
        <div v-else class="card-sub" style="margin: 0">
          Share of stage time per runtime, fastest → slowest · {{ sliceText
          }}<template v-if="source === 'warm' && sweep?.tiers?.some((t) => t.trim)">
            · trimmed tiers drop fastest + slowest</template
          >
        </div>
      </div>
      <div class="spacer"></div>
      <div
        class="control-group"
        :class="{ 'controls-hidden': hideControls }"
        :aria-hidden="hideControls || undefined"
        :inert="hideControls || undefined"
      >
        <button
          v-for="s in slices"
          :key="String(s.id)"
          :class="{ active: slice === s.id }"
          @click="picked = s.id"
        >
          {{ s.label }}
        </button>
      </div>
    </div>

    <div v-if="rows.length" class="st-rows" :style="rowScale">
      <div v-for="r in rows" :key="r.lang" class="st-row" :title="tip(r)">
        <div class="st-name">
          <span class="dot" :style="{ background: colors[r.lang] }"></span>
          <span class="mono">{{ langLabel(r.lang) }}</span>
        </div>
        <div class="st-bar">
          <span
            v-for="s in r.stages"
            :key="s.stage"
            class="st-seg"
            :style="{ width: s.pct + '%', background: STAGE_COLOR[s.stage] }"
            :title="segTip(r, s)"
            ><span v-if="s.pct >= 12" class="st-in">{{ pct(s.pct) }}</span></span
          >
        </div>
        <div class="st-total mono">
          <b>{{ fmtAuto(r.total) }}</b>
          <span class="st-bn"
            >{{ STAGE_LABELS[bottleneck(r)] }}
            {{ pct(r.stages.find((s) => s.stage === bottleneck(r))!.pct) }}</span
          >
        </div>
      </div>
    </div>
    <div v-else class="empty">No per-stage timings recorded for this source.</div>

    <div class="legend">
      <span v-for="(s, i) in STAGES" :key="s" class="legend-item" style="cursor: default"
        ><span class="dot" :style="{ background: STAGE_COLOR[s] }"></span>{{ i + 1 }}.
        {{ STAGE_LABELS[s] }}</span
      >
    </div>
  </div>
</template>

<style scoped>
.st-head {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 14px;
}
.st-rows {
  display: flex;
  flex-direction: column;
  gap: var(--st-gap, 10px);
}
.st-row {
  display: grid;
  grid-template-columns: minmax(110px, 170px) 1fr minmax(84px, auto);
  gap: 10px;
  align-items: center;
}
.st-name {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: var(--st-font, 12.5px);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.st-bar {
  display: flex;
  height: var(--st-bar-h, 24px);
  transition: height 0.2s ease;
  border-radius: 6px;
  overflow: hidden;
  background: var(--bg-elev-2);
}
.st-seg {
  display: flex;
  align-items: center;
  justify-content: center;
  min-width: 0;
  transition: width 0.25s ease;
}
.st-seg + .st-seg {
  box-shadow: inset 1px 0 0 var(--panel);
}
.st-in {
  font-size: var(--st-in-font, 10.5px);
  font-weight: 700;
  color: #fff;
  font-family: var(--font-mono);
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.35);
  white-space: nowrap;
}
.st-total {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  line-height: 1.2;
  font-variant-numeric: tabular-nums;
}
.st-total b {
  font-size: var(--st-font, 12.5px);
}
.st-bn {
  font-size: 10.5px;
  color: var(--text-faint);
  white-space: nowrap;
}
@media (max-width: 560px) {
  .st-row {
    grid-template-columns: 1fr auto;
  }
  .st-bar {
    grid-column: 1 / 3;
  }
}
</style>

<style scoped>
/* Controls stay in the layout (invisible) while hidden so toggling them never changes the header
   height on desktop. */
.controls-hidden {
  visibility: hidden;
  pointer-events: none;
}
@media (max-width: 900px) {
  .controls-hidden {
    display: none;
  }
}
</style>
