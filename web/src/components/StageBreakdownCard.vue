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
  guards: 'var(--color-c6)',
  factor_base: 'var(--color-c3)',
  sieve: 'var(--color-c4)',
  gf2: 'var(--color-c5)',
  extract: 'var(--color-c2)',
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
  <div>
    <div class="mb-14 flex flex-wrap items-start gap-12">
      <div>
        <div class="text-16 mb-2 font-semibold">Where the time goes (stage breakdown)</div>
        <div class="text-13 text-dim m-0">
          Share of inner time spent in each spec stage · {{ sliceText }} ·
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
        class="rounded-control border-line [&>button+button]:border-line *:bg-elev inline-flex overflow-hidden border *:rounded-none *:border-0 [&>button+button]:border-l"
        :class="{ 'pointer-events-none invisible max-[901px]:hidden': hideControls }"
        :aria-hidden="hideControls || undefined"
        :inert="hideControls || undefined"
      >
        <button
          class="btn"
          v-for="s in slices"
          :key="String(s.id)"
          :class="{ 'btn-active': slice === s.id }"
          @click="picked = s.id"
        >
          {{ s.label }}
        </button>
      </div>
    </div>

    <div v-if="rows.length" class="flex flex-col gap-[var(--st-gap,10px)]" :style="rowScale">
      <div
        v-for="r in rows"
        :key="r.lang"
        class="grid grid-cols-[minmax(110px,170px)_1fr_minmax(84px,auto)] items-center gap-10 max-[561px]:grid-cols-[1fr_auto]"
        :title="tip(r)"
      >
        <div
          class="flex items-center gap-8 overflow-hidden text-ellipsis whitespace-nowrap text-[var(--st-font,12.5px)]"
        >
          <span
            class="inline-block size-9 shrink-0 rounded-full"
            :style="{ background: colors[r.lang] }"
          ></span>
          <span class="font-mono">{{ langLabel(r.lang) }}</span>
        </div>
        <div
          class="rounded-control bg-elev-2 flex h-[var(--st-bar-h,24px)] overflow-hidden transition-[height] duration-200 ease-in-out max-[561px]:col-span-2"
        >
          <span
            v-for="s in r.stages"
            :key="s.stage"
            class="flex min-w-0 items-center justify-center transition-[width] duration-[250ms] ease-in-out [&+&]:shadow-[inset_1px_0_0_var(--color-panel)]"
            :style="{ width: s.pct + '%', background: STAGE_COLOR[s.stage] }"
            :title="segTip(r, s)"
            ><span
              v-if="s.pct >= 12"
              class="font-mono font-bold whitespace-nowrap text-[var(--st-in-font,10.5px)] text-white [text-shadow:0_1px_2px_rgba(0,0,0,0.35)]"
              >{{ pct(s.pct) }}</span
            ></span
          >
        </div>
        <div class="flex flex-col items-end font-mono leading-[1.2] tabular-nums">
          <b class="text-[var(--st-font,12.5px)]">{{ fmtAuto(r.total) }}</b>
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
      <span v-for="(s, i) in STAGES" :key="s"
        ><span
          class="inline-block size-9 rounded-full"
          :style="{ background: STAGE_COLOR[s] }"
        ></span
        >{{ i + 1 }}. {{ STAGE_LABELS[s] }}</span
      >
    </div>
  </div>
</template>
