<script setup lang="ts">
import { computed } from 'vue';
import { splitSegments } from '../../lib/chartSeries';
import type { SweepDoc, WorkPoint } from '../../metrics';
import { langLabel } from '../../runtimes';
import DigitsLineChart from './DigitsLineChart.vue';
import type { LineSeries } from './DigitsLineChart.vue';

const props = defineProps<{
  sweep: SweepDoc | null;
}>();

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
    <div class="mb-10">
      <div class="text-16 mb-2 font-semibold">Algorithmic work per digit count</div>
      <div class="text-13 text-dim m-0">
        Median counter value per digit count · log scale · plotted once because every conforming
        runtime records identical counters
      </div>
    </div>
    <DigitsLineChart
      :series="series"
      scale="log"
      :fmt-tick="(v: number) => v.toLocaleString('en-US')"
      y-label="counter value (log)"
      :tip-for="tipFor"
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
