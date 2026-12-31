<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { PARAM_TABLE_MIN_DIGITS } from '../chart';
import { STAGE_KEYS, STAGE_KEY_COLOR, STAGE_KEY_LABELS, stageSplit } from '../lib/chartSeries';
import type { StageKey } from '../lib/chartSeries';
import type { Run, SweepDoc } from '../metrics';
import { STAGES, langColors } from '../metrics';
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

// One colour per spec stage (plus unattributed), from the shared chart palette.
const STAGE_COLOR = STAGE_KEY_COLOR;
const STAGE_LABELS = STAGE_KEY_LABELS;

interface Slice {
  id: string;
  label: string;
  lo: number;
  hi: number;
}
const ALL: Slice = { id: 'all', label: 'All digits', lo: 0, hi: Infinity };
const picked = ref<string | null>(null);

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
  const pref = [39, 45, 48, 55].filter((d) => ds.includes(d));
  return pref.length ? pref : ds.slice(-3);
});
const rangeText = computed(() => {
  const ds = digitsPresent.value;
  return ds.length ? ds[0] + '–' + ds[ds.length - 1] + 'd' : '';
});
// Detailed: the v3-regime range (21–49d) is the default so the 50–55d vectors, which dominate a
// summed total, don't drown out everything else.
const slices = computed<Slice[]>(() => [
  { id: '21-49', label: '21–49d (default)', lo: 21, hi: PARAM_TABLE_MIN_DIGITS - 1 },
  { id: '50-55', label: '50–55d', lo: PARAM_TABLE_MIN_DIGITS, hi: Infinity },
  { ...ALL, label: 'All' + (rangeText.value ? ' (' + rangeText.value + ')' : '') },
  ...anchors.value.map((d) => ({ id: String(d), label: d + 'd', lo: d, hi: d })),
]);
const slice = computed<Slice>(() => {
  if (props.hideControls) return ALL;
  return slices.value.find((s) => s.id === picked.value) ?? slices.value[0];
});
// Detailed only: show the time no stage accounts for as its own segment.
const keys = computed<StageKey[]>(() => (props.hideControls ? [...STAGES] : STAGE_KEYS));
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
  stages: { stage: StageKey; ms: number; pct: number }[];
}

const rows = computed<Row[]>(() => {
  const sl = slice.value;
  return props.langs
    .map((l) => {
      let ss: Sample[] = (data.value[l] ?? []).filter(
        (s) => s.stage && s.digits >= sl.lo && s.digits <= sl.hi,
      );
      if (props.source === 'warm') ss = trimSamples(ss, tiers.value);
      const sums = keys.value.map((st) => ({
        stage: st,
        ms: ss.reduce((a, s) => a + (stageSplit(s)?.[st] ?? 0), 0),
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
function bottleneck(r: Row): StageKey {
  return r.stages.reduce((a, s) => (s.pct > a.pct ? s : a), r.stages[0]).stage;
}
function tip(r: Row): string {
  return [
    langLabel(r.lang) +
      ' · ' +
      (slice.value.id === 'all' ? 'all digits' : slice.value.label.replace(' (default)', '')) +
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
  slice.value.id === 'all'
    ? 'summed over every solved vector'
    : 'summed over the ' + slice.value.label.replace(' (default)', '') + ' vectors',
);
</script>

<template>
  <div>
    <div class="mb-14 flex flex-wrap items-start gap-12">
      <div>
        <div class="text-16 mb-2 font-semibold">Where the time goes (stage breakdown)</div>
        <div class="text-13 text-dim m-0">
          Share of inner time spent in each spec stage{{
            hideControls ? '' : ' (and unattributed)'
          }}
          · {{ sliceText }} ·
          {{
            source === 'warm'
              ? 'warm sweep'
              : 'cold conformance (includes per-process startup overhead outside stages)'
          }}<template v-if="source === 'warm' && sweep?.tiers?.some((t) => t.trim)">
            · trimmed tiers drop fastest + slowest</template
          >
        </div>
      </div>
      <div class="flex-auto"></div>
      <div
        class="seg"
        :class="{ 'pointer-events-none invisible max-[901px]:hidden': hideControls }"
        :aria-hidden="hideControls || undefined"
        :inert="hideControls || undefined"
      >
        <button
          class="btn"
          v-for="s in slices"
          :key="s.id"
          :class="{ 'btn-active': slice.id === s.id }"
          @click="picked = s.id"
        >
          {{ s.label }}
        </button>
      </div>
    </div>

    <div v-if="rows.length" class="flex flex-col gap-(--st-gap,10px)" :style="rowScale">
      <div
        v-for="r in rows"
        :key="r.lang"
        class="grid grid-cols-[minmax(110px,170px)_1fr_minmax(84px,auto)] items-center gap-10 max-[561px]:grid-cols-[1fr_auto]"
        :title="tip(r)"
      >
        <div
          class="flex items-center gap-8 overflow-hidden text-(length:--st-font,12.5px) text-ellipsis whitespace-nowrap"
        >
          <span
            class="inline-block size-9 shrink-0 rounded-full"
            :style="{ background: colors[r.lang] }"
          ></span>
          <span class="font-mono">{{ langLabel(r.lang) }}</span>
        </div>
        <div
          class="rounded-control bg-elev-2 flex h-(--st-bar-h,24px) overflow-hidden transition-[height] duration-200 ease-in-out max-[561px]:col-span-2"
        >
          <span
            v-for="s in r.stages"
            :key="s.stage"
            class="flex min-w-0 items-center justify-center transition-[width] duration-250 ease-in-out [&+&]:shadow-[inset_1px_0_0_var(--color-panel)]"
            :style="{ width: s.pct + '%', background: STAGE_COLOR[s.stage] }"
            :title="segTip(r, s)"
            ><span
              v-if="s.pct >= 12"
              class="font-mono text-(length:--st-in-font,10.5px) font-bold whitespace-nowrap text-white text-shadow-[0_1px_2px_rgba(0,0,0,0.35)]"
              >{{ pct(s.pct) }}</span
            ></span
          >
        </div>
        <div class="flex flex-col items-end font-mono leading-[1.2] tabular-nums">
          <b class="text-(length:--st-font,12.5px)">{{ fmtAuto(r.total) }}</b>
          <span class="text-faint text-[10.5px] whitespace-nowrap"
            >{{ STAGE_LABELS[bottleneck(r)] }}
            {{ pct(r.stages.find((s) => s.stage === bottleneck(r))!.pct) }}</span
          >
        </div>
      </div>
    </div>
    <div v-else class="text-13 text-faint p-24 text-center">
      No per-stage timings recorded for this source.
    </div>

    <div
      class="text-12 text-dim mt-10 flex flex-wrap gap-14 select-none *:inline-flex *:cursor-default *:items-center *:gap-6"
    >
      <span v-for="(s, i) in keys" :key="s"
        ><span
          class="inline-block size-9 rounded-full"
          :style="{ background: STAGE_COLOR[s] }"
        ></span
        >{{ s === 'unattributed' ? '' : i + 1 + '. ' }}{{ STAGE_LABELS[s] }}</span
      >
    </div>
  </div>
</template>
