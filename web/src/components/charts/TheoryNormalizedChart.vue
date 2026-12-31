<script setup lang="ts">
import { computed, ref } from 'vue';
import { PARAM_TABLE_MIN_DIGITS } from '../../chart';
import { splitSegments } from '../../lib/chartSeries';
import { predictWork, sweepCounterMap } from '../../lib/costModel';
import type { Run, SweepDoc } from '../../metrics';
import { colorFor, langLabel } from '../../runtimes';
import type { Metric } from '../../sweepData';
import { bucketize, lnShape, samplesFor } from '../../sweepData';
import { fmtAuto } from '../../units';
import DigitsLineChart from './DigitsLineChart.vue';
import type { LineSeries } from './DigitsLineChart.vue';

const props = defineProps<{
  run: Run | null;
  sweep: SweepDoc | null;
  langs: string[];
  metric: Metric;
}>();

const REFS = [24, 30, 40, 48];
const refDigit = ref(30);
const basis = ref<'model' | 'ln'>('model');

const data = computed(() => samplesFor('warm', props.langs, props.run, props.sweep));
const counters = computed(() => sweepCounterMap(props.sweep));

function denom(digits: number): number {
  if (basis.value === 'ln') return lnShape(digits);
  return predictWork(digits, counters.value.get(digits)).work;
}

const rows = computed(() =>
  props.langs
    .map((l) => {
      const bs = bucketize(data.value[l] ?? [], props.metric, props.sweep?.tiers).filter(
        (b) => denom(b.digits) > 0,
      );
      const eligible = bs.filter((b) => b.digits >= 24);
      // The reference digit, or the nearest recorded digit count >= 24d when this series skips it.
      const refPt = [...eligible].sort(
        (a, b) => Math.abs(a.digits - refDigit.value) - Math.abs(b.digits - refDigit.value),
      )[0];
      if (!refPt) return null;
      const r0 = refPt.med / denom(refPt.digits);
      return {
        lang: l,
        refAt: refPt.digits,
        pts: bs.map((b) => {
          const raw = b.med / denom(b.digits);
          return { digits: b.digits, v: raw / r0, raw };
        }),
      };
    })
    .filter((r): r is NonNullable<typeof r> => r != null),
);

const series = computed<LineSeries[]>(() =>
  rows.value.map((r) => ({
    key: r.lang,
    label: langLabel(r.lang),
    color: colorFor(props.langs, r.lang),
    // Under the Spec v5 cost model the 50d parameter jump is inside W(N), so keep lines continuous;
    // under asymptotic L_N[1/2, 1] split across 49->50d to show the unmodeled parameter-table step.
    segments: splitSegments(
      r.pts,
      (p) => p.v > 0,
      basis.value === 'ln' ? PARAM_TABLE_MIN_DIGITS : null,
    ),
  })),
);

function tipFor(d: number) {
  const out = rows.value.flatMap((r) => {
    const p = r.pts.find((x) => x.digits === d);
    return p ? [{ r, p }] : [];
  });
  if (!out.length) return null;
  out.sort((a, b) => b.p.v - a.p.v);
  const unit = basis.value === 'model' ? 'per op' : 'per L_N';
  return {
    title: d + ' digits · ' + (basis.value === 'model' ? 'time ÷ W(N)' : 'time ÷ L_N[½, 1]'),
    rows: out.map(
      ({ r, p }) =>
        `${langLabel(r.lang)}: ${p.v.toFixed(2)}× ref  (raw ${fmtAuto(p.raw)} ${unit}, ref ${r.refAt}d)`,
    ),
  };
}
</script>

<template>
  <div>
    <div class="mb-10 flex flex-wrap items-center gap-12">
      <div>
        <div class="text-16 mb-2 font-semibold">
          {{
            basis === 'model'
              ? 'Time ÷ Spec v5 cost model W(N), normalized'
              : 'Time ÷ L_N[½, 1], normalized'
          }}
        </div>
        <div class="text-13 text-dim m-0">
          {{ metric === 'inner' ? 'Inner' : 'Wall' }} median time divided by
          {{ basis === 'model' ? 'predicted Spec v5 work W(N)' : 'asymptotic L_N[½, 1]' }}, scaled
          to 1.0 at the reference digit · flat at 1.0 = matches theory · log scale
        </div>
      </div>
      <div class="flex-auto"></div>
      <div class="flex flex-wrap items-center gap-8">
        <span class="text-12 text-faint font-semibold tracking-[0.06em] uppercase">Model</span>
        <div class="seg">
          <button class="btn" :class="{ 'btn-active': basis === 'model' }" @click="basis = 'model'">
            Spec v5 W(N)
          </button>
          <button class="btn" :class="{ 'btn-active': basis === 'ln' }" @click="basis = 'ln'">
            L<sub>N</sub>[½, 1]
          </button>
        </div>
        <span class="text-12 text-faint font-semibold tracking-[0.06em] uppercase">Reference</span>
        <div class="seg">
          <button
            v-for="d in REFS"
            :key="d"
            class="btn"
            :class="{ 'btn-active': refDigit === d }"
            @click="refDigit = d"
          >
            {{ d }}d
          </button>
        </div>
      </div>
    </div>

    <DigitsLineChart
      :series="series"
      scale="log"
      :fmt-tick="(v: number) => v.toFixed(v >= 10 ? 0 : 2) + '×'"
      :y-label="
        basis === 'model' ? '(time ÷ W) ÷ reference (log)' : '(time ÷ L_N) ÷ reference (log)'
      "
      :ref-lines="[1]"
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
      The dashed line is 1.0× (matches {{ basis === 'model' ? 'Spec v5 W(N)' : 'L_N[½, 1]' }}).
      <template v-if="basis === 'model'">
        Because W(N) incorporates the 50d parameter-table switch directly, the ratio stays
        continuous across 49d→50d; remaining deviations reflect per-language overhead and sieve vs
        GF(2) speed differences.
      </template>
      <template v-else>
        Each series is normalized once at its reference digit (the nearest recorded digit count ≥
        24d), so the unmodeled step between 49d and 50d, where the parameter table takes over, stays
        visible; lines are not joined across it.
      </template>
    </p>
  </div>
</template>
