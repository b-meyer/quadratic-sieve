<script setup lang="ts">
import { computed, ref } from 'vue';
import { splitSegments } from '../../lib/chartSeries';
import { bestFits } from '../../lib/theory';
import type { SweepDoc, WorkPoint } from '../../metrics';
import { langLabel } from '../../runtimes';
import DigitsLineChart from './DigitsLineChart.vue';
import type { FitOverlay, LineSeries } from './DigitsLineChart.vue';

const props = defineProps<{
  sweep: SweepDoc | null;
}>();

const showFit = ref(true);
const work = computed(() => props.sweep?.work_summary ?? null);

// deps_tried is shown in the tooltip only (it is near-constant and would just clutter the plot).
const PLOTTED = [
  { key: 'B', label: 'B (smoothness bound)', color: 'var(--color-c1)' },
  { key: 'fb_size', label: 'Factor base size', color: 'var(--color-c2)' },
  { key: 'polys', label: 'Polynomials', color: 'var(--color-c3)' },
  { key: 'relations', label: 'Relations', color: 'var(--color-c4)' },
  { key: 'partial_relations', label: 'Partial relations', color: 'var(--color-c5)' },
  { key: 'combined_relations', label: 'Combined relations', color: 'var(--color-c6)' },
] as const;
const TIP_KEYS: (keyof WorkPoint)[] = [...PLOTTED.map((p) => p.key), 'deps_tried'];

const series = computed<LineSeries[]>(() =>
  PLOTTED.map((p) => ({
    key: p.key,
    label: p.label,
    color: p.color,
    segments: splitSegments(
      (work.value?.digits ?? []).map((d) => ({ digits: d.digits, v: d[p.key] })),
      (pt) => pt.v > 0,
    ),
  })),
);

function tipFor(d: number) {
  const w = work.value?.digits.find((x) => x.digits === d);
  if (!w) return null;
  return {
    title: d + ' digits · median over vectors',
    rows: TIP_KEYS.map((k) => k.padEnd(19) + Number(w[k]).toLocaleString('en-US')),
  };
}

const counterFits = computed(() => {
  if (!showFit.value || !work.value) return [];
  return PLOTTED.map((c) => {
    const pts = work
      .value!.digits.map((row) => ({ digits: row.digits, med: row[c.key] }))
      .filter((p) => p.med > 0);
    return { ...c, segs: bestFits(pts) };
  }).filter((c) => c.segs.length > 0);
});
const fitOverlays = computed<FitOverlay[]>(() =>
  counterFits.value.flatMap((c) =>
    c.segs.map((f) => ({ key: c.key + '-' + f.from, color: c.color, curve: f.curve })),
  ),
);

const totals = computed(() => {
  const t = work.value?.targets ?? [];
  return {
    n: t.length,
    mismatched: t.filter((x) => x.mismatched_runs > 0).length,
    timeouts: t.reduce((a, x) => a + x.timeout_runs, 0),
    ok: t.reduce((a, x) => a + x.ok_runs, 0),
    matched: t.reduce((a, x) => a + x.matched_runs, 0),
  };
});
</script>

<template>
  <div v-if="work">
    <div class="mb-10 flex flex-wrap items-center gap-12">
      <div>
        <div class="text-16 mb-2 font-semibold">Algorithmic work per digit count</div>
        <div class="text-13 text-dim m-0">
          Median counter value per digit count · log scale · plotted once because every conforming
          runtime records identical counters
        </div>
      </div>
      <div class="flex-auto"></div>
      <button
        class="btn"
        :class="{ 'btn-active': showFit }"
        title="Empirical best fit L_N[½, α] per counter, split at 50d"
        @click="showFit = !showFit"
      >
        Best fit
      </button>
    </div>
    <DigitsLineChart
      :series="series"
      scale="log"
      :fmt-tick="(v: number) => v.toLocaleString('en-US')"
      y-label="counter value (log)"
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
      v-if="counterFits.length"
      class="text-12 text-dim mt-6 flex flex-wrap gap-x-14 gap-y-4 font-mono"
    >
      <span v-for="c in counterFits" :key="'fit-' + c.key" class="inline-flex items-center gap-6">
        <svg width="16" height="8">
          <line
            x1="0"
            x2="16"
            y1="4"
            y2="4"
            :stroke="c.color"
            stroke-width="2.2"
            stroke-dasharray="1.5 3.5"
            stroke-linecap="round"
          />
        </svg>
        {{ c.label }}:
        <template v-for="(f, i) in c.segs" :key="f.from"
          ><template v-if="i"> / </template>{{ f.from }}–{{ f.to }}d α={{
            f.alpha.toFixed(2)
          }}</template
        >
      </span>
    </div>
    <p class="text-12 text-faint m-0 mt-8">
      Lines are not joined across 49d → 50d: Spec v5 switches to the msieve/YAFU parameter table at
      50d (dotted rule).
    </p>

    <div class="mt-20">
      <div class="text-16 mb-2 font-semibold">7-counter agreement</div>
      <div class="text-13 text-dim mb-8">
        {{ totals.matched.toLocaleString('en-US') }} of {{ totals.ok.toLocaleString('en-US') }} ok
        runs match the reference on all 7 counters · {{ totals.mismatched }} target{{
          totals.mismatched === 1 ? '' : 's'
        }}
        with mismatches · {{ totals.timeouts }} timeout{{ totals.timeouts === 1 ? '' : 's' }}
        (counted separately, never as mismatches)
      </div>
      <div class="border-line rounded-control max-h-320 overflow-auto border">
        <table class="text-12 w-full border-collapse font-mono tabular-nums">
          <thead class="bg-elev text-faint sticky top-0 text-left">
            <tr class="*:px-10 *:py-4 *:font-semibold">
              <th>Target</th>
              <th class="text-right">Matched / ok</th>
              <th class="text-right">Mismatched</th>
              <th class="text-right">Timeouts</th>
              <th class="text-right">Other fails</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="t in work.targets" :key="t.lang" class="border-line border-t *:px-10 *:py-3">
              <td class="font-sans">{{ langLabel(t.lang) }}</td>
              <td
                class="text-right"
                :class="t.matched_runs === t.ok_runs ? 'text-pass' : 'text-fail'"
              >
                {{ t.matched_runs }}/{{ t.ok_runs }}
              </td>
              <td
                class="text-right"
                :class="t.mismatched_runs ? 'text-fail font-bold' : 'text-dim'"
              >
                {{ t.mismatched_runs
                }}<template v-if="t.mismatched_keys.length">
                  ({{ t.mismatched_keys.join(', ') }})</template
                >
              </td>
              <td class="text-right" :class="t.timeout_runs ? 'text-xfail' : 'text-dim'">
                {{ t.timeout_runs }}
              </td>
              <td class="text-right" :class="t.other_fail_runs ? 'text-xfail' : 'text-dim'">
                {{ t.other_fail_runs }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
  <div v-else class="text-13 text-faint p-24 text-center">No work summary in this bundle.</div>
</template>
