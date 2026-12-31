<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { splitSegments } from '../../lib/chartSeries';
import { bestFits } from '../../lib/theory';
import type { SweepDoc, SweepLang } from '../../metrics';
import { avgFamily, colorFor, familyMembers, isAvgKey, langLabel } from '../../runtimes';
import { geomean } from '../../sweepData';
import { median } from '../../sweepData';
import { fmtAuto, fmtPct } from '../../units';
import DigitsLineChart from './DigitsLineChart.vue';
import type { FitOverlay, LineSeries } from './DigitsLineChart.vue';

const props = defineProps<{
  sweep: SweepDoc | null;
  langs: string[];
}>();

type Key =
  | 'rss_mb'
  | 'peak_rss_mb'
  | 'cpu_ms'
  | 'cpu_util'
  | 'minflt'
  | 'majflt'
  | 'nvcsw'
  | 'nivcsw';
const METRICS: { key: Key; label: string; title: string }[] = [
  { key: 'rss_mb', label: 'RSS', title: 'Current resident memory (MB)' },
  { key: 'peak_rss_mb', label: 'Peak RSS', title: 'Process high-water mark (MB)' },
  { key: 'cpu_ms', label: 'CPU time', title: 'User + system CPU time' },
  { key: 'cpu_util', label: 'CPU util', title: 'CPU time ÷ wall time' },
  { key: 'minflt', label: 'Minor faults', title: 'Minor page faults' },
  { key: 'majflt', label: 'Major faults', title: 'Major page faults' },
  { key: 'nvcsw', label: 'Voluntary ctx', title: 'Voluntary context switches' },
  { key: 'nivcsw', label: 'Involuntary ctx', title: 'Involuntary context switches' },
];
const metric = ref<Key>('rss_mb');
const scalePick = ref<'log' | 'linear' | null>(null);
const showFit = ref(true);
watch(metric, () => (scalePick.value = null));

function fmtValue(k: Key, v: number): string {
  if (k === 'rss_mb' || k === 'peak_rss_mb')
    return (v >= 100 ? v.toFixed(0) : v.toFixed(1)) + ' MB';
  if (k === 'cpu_ms') return fmtAuto(v);
  if (k === 'cpu_util') return fmtPct(v);
  return Math.round(v).toLocaleString('en-US');
}

/**
 * One target's per-digit values for a metric: the columnar `resources`, else bucket medians, else
 * the median over that digit's vectors.
 */
function lookup(l: SweepLang | undefined, k: Key): Map<number, number> {
  const out = new Map<number, number>();
  if (!l) return out;
  const res = l.resources;
  const col = res && (res as unknown as Record<string, (number | null)[] | undefined>)[k];
  if (res && col) {
    res.digits.forEach((d, i) => {
      const v = col[i];
      if (v != null && Number.isFinite(v)) out.set(d, v);
    });
    return out;
  }
  if (k === 'peak_rss_mb' || k === 'cpu_ms' || k === 'cpu_util') {
    for (const b of l.buckets ?? []) {
      const m = b[k]?.median;
      if (m != null && Number.isFinite(m)) out.set(b.digits, m);
    }
    if (out.size) return out;
    const by = new Map<number, number[]>();
    for (const v of l.vectors) {
      const x = v[k];
      if (v.status === 'ok' && x != null)
        (by.get(v.digits) ?? by.set(v.digits, []).get(v.digits)!).push(x);
    }
    for (const [d, xs] of by) out.set(d, median(xs));
  }
  return out;
}

function valuesFor(name: string, k: Key): Map<number, number> {
  const langs = props.sweep?.languages ?? {};
  if (!isAvgKey(name)) return lookup(langs[name], k);
  // Avg view: median over the family's targets at each digit count.
  const members = familyMembers(Object.keys(langs), avgFamily(name)).map((n) =>
    lookup(langs[n], k),
  );
  const by = new Map<number, number[]>();
  for (const m of members) for (const [d, v] of m) (by.get(d) ?? by.set(d, []).get(d)!).push(v);
  return new Map([...by].map(([d, vs]) => [d, median(vs)]));
}

const table = computed(() =>
  props.langs
    .map((l) => ({ lang: l, vals: valuesFor(l, metric.value) }))
    .filter((r) => r.vals.size > 0),
);

// Log suits memory / CPU / counts; linear when the metric is a fraction or zeros dominate.
const autoScale = computed<'log' | 'linear'>(() => {
  if (metric.value === 'cpu_util') return 'linear';
  let n = 0,
    pos = 0;
  for (const r of table.value)
    for (const v of r.vals.values()) {
      n++;
      if (v > 0) pos++;
    }
  return n > 0 && pos / n >= 0.5 ? 'log' : 'linear';
});
const scale = computed(() => scalePick.value ?? autoScale.value);

const series = computed<LineSeries[]>(() =>
  table.value.map((r) => ({
    key: r.lang,
    label: langLabel(r.lang),
    color: colorFor(props.langs, r.lang),
    segments: splitSegments(
      [...r.vals.entries()].sort((a, b) => a[0] - b[0]).map(([digits, v]) => ({ digits, v })),
      (p) => (scale.value === 'log' ? p.v > 0 : true),
      null,
    ),
  })),
);

const canFit = computed(() => scale.value === 'log' && metric.value !== 'cpu_util');
const repSeries = computed(() => {
  if (!canFit.value) return [];
  const by = new Map<number, number[]>();
  for (const r of table.value)
    for (const [digits, v] of r.vals)
      if (v > 0) (by.get(digits) ?? by.set(digits, []).get(digits)!).push(v);
  return [...by.entries()]
    .sort((a, b) => a[0] - b[0])
    .map(([digits, vs]) => ({ digits, med: geomean(vs) }));
});
const fits = computed(() => (canFit.value && showFit.value ? bestFits(repSeries.value) : []));
const fitOverlays = computed<FitOverlay[]>(() =>
  fits.value.map((f) => ({ key: 'fit-' + f.from, curve: f.curve })),
);

function tipFor(d: number) {
  const rows = table.value
    .filter((r) => r.vals.has(d))
    .sort((a, b) => b.vals.get(d)! - a.vals.get(d)!)
    .map((r) => `${langLabel(r.lang)}: ${fmtValue(metric.value, r.vals.get(d)!)}`);
  const m = METRICS.find((x) => x.key === metric.value)!;
  return rows.length ? { title: d + ' digits · ' + m.title, rows } : null;
}
</script>

<template>
  <div>
    <div class="mb-10 flex flex-wrap items-center gap-12">
      <div>
        <div class="text-16 mb-2 font-semibold">
          {{ METRICS.find((m) => m.key === metric)!.title }}
        </div>
        <div class="text-13 text-dim m-0">
          Median over the vectors solved at each digit count ·
          <template v-if="metric === 'rss_mb'"
            >current RSS (peak RSS is a process high-water mark)</template
          ><template v-else>{{ METRICS.find((m) => m.key === metric)!.label }}</template>
        </div>
      </div>
      <div class="flex-auto"></div>
      <div class="flex flex-wrap items-center gap-8">
        <button
          v-if="canFit"
          class="btn"
          :class="{ 'btn-active': showFit }"
          title="Empirical best fit L_N[½, α] on the geomean of shown runtimes, split at 50d"
          @click="showFit = !showFit"
        >
          Best fit
        </button>
        <div class="seg">
          <button
            v-for="s in ['log', 'linear'] as const"
            :key="s"
            class="btn"
            :class="{ 'btn-active': scale === s }"
            @click="scalePick = s"
          >
            {{ s === 'log' ? 'Log' : 'Linear' }}
          </button>
        </div>
      </div>
    </div>
    <div class="mb-10 flex flex-wrap gap-6">
      <button
        v-for="m in METRICS"
        :key="m.key"
        class="btn text-12"
        :class="{ 'btn-active': metric === m.key }"
        :title="m.title"
        @click="metric = m.key"
      >
        {{ m.label }}
      </button>
    </div>

    <DigitsLineChart
      :series="series"
      :scale="scale"
      :fmt-tick="(v: number) => fmtValue(metric, v)"
      :y-label="METRICS.find((m) => m.key === metric)!.label + (scale === 'log' ? ' (log)' : '')"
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
      <span v-if="fits.length" class="cursor-default">
        <svg width="22" height="8">
          <line
            x1="0"
            x2="22"
            y1="4"
            y2="4"
            stroke="var(--color-accent)"
            stroke-width="2.4"
            stroke-dasharray="1.5 4"
            stroke-linecap="round"
          />
        </svg>
        Best fit (geomean):
        <template v-for="(f, i) in fits" :key="f.from"
          ><template v-if="i"> · </template>{{ f.from }}–{{ f.to }}d α =
          {{ f.alpha.toFixed(2) }} (R² = {{ f.r2.toFixed(2) }})</template
        >
      </span>
    </div>
    <p v-if="scale === 'log'" class="text-12 text-faint m-0 mt-8">
      Log scale hides zero values; switch to Linear to see them.
    </p>
  </div>
</template>
