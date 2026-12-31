<script setup lang="ts">
import { computed, ref } from 'vue';
import {
  stageMediansByDigit,
  splitSegments,
  STAGE_KEYS,
  STAGE_KEY_COLOR,
  STAGE_KEY_LABELS,
} from '../../lib/chartSeries';
import { bestFits } from '../../lib/theory';
import type { SweepDoc } from '../../metrics';
import { avgFamily, isAvgKey, langLabel, langMeta } from '../../runtimes';
import { samplesFor, trimSamples } from '../../sweepData';
import { fmtAuto } from '../../units';
import DigitsLineChart from './DigitsLineChart.vue';
import type { FitOverlay, LineSeries } from './DigitsLineChart.vue';

const props = defineProps<{
  sweep: SweepDoc | null;
  langs: string[];
}>();

type Mode = 'abs' | 'delta';
const mode = ref<Mode>('abs');
const showFit = ref(true);
const pickedRuntime = ref('');
const pickedBaseline = ref('');

const tiers = computed(() => props.sweep?.tiers);
const data = computed(() => samplesFor('warm', props.langs, null, props.sweep));
const byLang = computed(() => {
  const out: Record<string, ReturnType<typeof stageMediansByDigit>> = {};
  for (const l of props.langs)
    out[l] = stageMediansByDigit(trimSamples(data.value[l] ?? [], tiers.value));
  return out;
});
const shown = computed(() => props.langs.filter((l) => byLang.value[l]?.size));

function familyOf(n: string): string {
  return isAvgKey(n) ? avgFamily(n) : langMeta(n).family;
}
// Default baseline: the fastest C build in the view (c-gcc14-native when present).
const baseline = computed(() => {
  if (shown.value.includes(pickedBaseline.value)) return pickedBaseline.value;
  return (
    shown.value.find((n) => n === 'c-gcc14-native') ??
    shown.value.find((n) => familyOf(n) === 'c') ??
    shown.value[0] ??
    ''
  );
});
const runtime = computed(() => {
  if (mode.value === 'abs') {
    return shown.value.includes(pickedRuntime.value) ? pickedRuntime.value : baseline.value;
  }
  if (shown.value.includes(pickedRuntime.value) && pickedRuntime.value !== baseline.value)
    return pickedRuntime.value;
  return (
    shown.value.find((n) => n === 'csharp-net10-aot') ??
    shown.value.find((n) => n !== baseline.value) ??
    baseline.value
  );
});

const rows = computed(() => byLang.value[runtime.value] ?? new Map());
const base = computed(() => byLang.value[baseline.value] ?? new Map());

const series = computed<LineSeries[]>(() =>
  STAGE_KEYS.map((k) => {
    const pts = [...rows.value.entries()].map(([digits, r]) => ({
      digits,
      v:
        mode.value === 'abs'
          ? r[k]
          : base.value.has(digits)
            ? r[k] - base.value.get(digits)![k]
            : NaN,
    }));
    return {
      key: k,
      label: STAGE_KEY_LABELS[k],
      color: STAGE_KEY_COLOR[k],
      segments: splitSegments(
        pts,
        (p) => (mode.value === 'abs' ? p.v > 0 : Number.isFinite(p.v)),
        null,
      ),
    };
  }),
);

function fmtDelta(v: number): string {
  if (v === 0) return '0';
  return (v > 0 ? '+' : '\u2212') + fmtAuto(Math.abs(v));
}
const stageFits = computed(() => {
  if (mode.value !== 'abs' || !showFit.value) return [];
  return series.value
    .map((s) => {
      const pts = s.segments
        .flat()
        .filter((p) => p.v > 0)
        .map((p) => ({ digits: p.digits, med: p.v }));
      return { key: s.key, label: s.label, color: s.color, segs: bestFits(pts) };
    })
    .filter((s) => s.segs.length > 0);
});
const fitOverlays = computed<FitOverlay[]>(() =>
  stageFits.value.flatMap((s) =>
    s.segs.map((f) => ({ key: s.key + '-' + f.from, color: s.color, curve: f.curve })),
  ),
);

function tipFor(d: number) {
  const r = rows.value.get(d);
  if (!r) return null;
  const b = base.value.get(d);
  const total = STAGE_KEYS.reduce((a, k) => a + r[k], 0);
  return {
    title:
      langLabel(runtime.value) +
      (mode.value === 'delta' ? ' − ' + langLabel(baseline.value) : '') +
      ' · ' +
      d +
      ' digits',
    rows: [
      ...STAGE_KEYS.map(
        (k) =>
          STAGE_KEY_LABELS[k].padEnd(13) +
          fmtAuto(r[k]).padStart(10) +
          (total > 0 ? (' ' + ((r[k] / total) * 100).toFixed(1) + '%').padStart(8) : '') +
          (mode.value === 'delta' && b ? '  Δ ' + fmtDelta(r[k] - b[k]) : ''),
      ),
      'Σ'.padEnd(13) + fmtAuto(total).padStart(10),
    ],
  };
}
</script>

<template>
  <div>
    <div class="mb-10 flex flex-wrap items-center gap-12">
      <div>
        <div class="text-16 mb-2 font-semibold">
          Stage time across digits<template v-if="mode === 'delta'">
            · Δ vs {{ langLabel(baseline) }}</template
          >
        </div>
        <div class="text-13 text-dim m-0">
          Median ms per stage at each digit count, plus the time no stage accounts for ·
          <template v-if="mode === 'abs'">log scale</template
          ><template v-else
            >stage-by-stage overhead against the baseline (signed log scale)</template
          >
        </div>
      </div>
      <div class="flex-auto"></div>
      <div class="flex flex-wrap items-center gap-8">
        <button
          v-if="mode === 'abs'"
          class="btn"
          :class="{ 'btn-active': showFit }"
          title="Empirical best fit L_N[½, α] per stage, split at 50d"
          @click="showFit = !showFit"
        >
          Best fit
        </button>
        <div class="seg">
          <button class="btn" :class="{ 'btn-active': mode === 'abs' }" @click="mode = 'abs'">
            Absolute (ms)
          </button>
          <button class="btn" :class="{ 'btn-active': mode === 'delta' }" @click="mode = 'delta'">
            Δ ms vs baseline
          </button>
        </div>
        <span class="text-12 text-faint font-semibold tracking-[0.06em] uppercase">Runtime</span>
        <select
          :value="runtime"
          @change="pickedRuntime = ($event.target as HTMLSelectElement).value"
        >
          <option v-for="l in shown" :key="l" :value="l">{{ langLabel(l) }}</option>
        </select>
        <template v-if="mode === 'delta'">
          <span class="text-12 text-faint font-semibold tracking-[0.06em] uppercase">Baseline</span>
          <select
            :value="baseline"
            @change="pickedBaseline = ($event.target as HTMLSelectElement).value"
          >
            <option v-for="l in shown" :key="l" :value="l">{{ langLabel(l) }}</option>
          </select>
        </template>
      </div>
    </div>

    <DigitsLineChart
      :series="series"
      :scale="mode === 'abs' ? 'log' : 'symlog'"
      :fmt-tick="(v: number) => (mode === 'abs' ? fmtAuto(v) : fmtDelta(v))"
      :y-label="mode === 'abs' ? 'ms per stage (log)' : 'Δ ms vs baseline (signed log)'"
      :ref-lines="mode === 'delta' ? [0] : []"
      :tip-for="tipFor"
      :fit-overlays="fitOverlays"
      show-break
    />

    <div
      class="text-12 text-dim mt-10 flex flex-wrap gap-14 select-none *:inline-flex *:cursor-default *:items-center *:gap-6"
    >
      <span v-for="s in series" :key="s.key"
        ><span class="inline-block size-9 rounded-full" :style="{ background: s.color }"></span
        >{{ s.label }}</span
      >
    </div>
    <div
      v-if="stageFits.length"
      class="text-12 text-dim mt-6 flex flex-wrap gap-x-14 gap-y-4 font-mono"
    >
      <span v-for="s in stageFits" :key="'fit-' + s.key" class="inline-flex items-center gap-6">
        <svg width="16" height="8">
          <line
            x1="0"
            x2="16"
            y1="4"
            y2="4"
            :stroke="s.color"
            stroke-width="2.2"
            stroke-dasharray="1.5 3.5"
            stroke-linecap="round"
          />
        </svg>
        {{ s.label }}:
        <template v-for="(f, i) in s.segs" :key="f.from"
          ><template v-if="i"> / </template>{{ f.from }}–{{ f.to }}d α={{
            f.alpha.toFixed(2)
          }}</template
        >
      </span>
    </div>
    <p class="text-12 text-faint m-0 mt-8">
      Unattributed = inner time − Σ stage times (never below 0). The dotted rule marks the 50d
      parameter-table break.
    </p>
  </div>
</template>
