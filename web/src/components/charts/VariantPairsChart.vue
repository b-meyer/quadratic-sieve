<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { splitSegments } from '../../lib/chartSeries';
import type { SweepDoc } from '../../metrics';
import { colorFor, familyLabel } from '../../runtimes';
import DigitsLineChart from './DigitsLineChart.vue';
import type { LineSeries } from './DigitsLineChart.vue';

const props = defineProps<{
  sweep: SweepDoc | null;
}>();

const pairs = computed(() => props.sweep?.variant_pairs ?? []);
const families = computed(() => [...new Set(pairs.value.map((p) => p.family))]);

// "key" = the first pair of each family: a readable overview instead of every pair at once.
const family = ref<string>('key');
const override = ref<Set<string> | null>(null);
const ciPick = ref<boolean | null>(null);
watch(family, () => (override.value = null));

const keyIds = computed(
  () => new Set(families.value.map((f) => pairs.value.find((p) => p.family === f)!.id)),
);
const chips = computed(() =>
  family.value === 'key' ? pairs.value : pairs.value.filter((p) => p.family === family.value),
);
const baseIds = computed(() =>
  family.value === 'key' ? keyIds.value : new Set(chips.value.map((p) => p.id)),
);
const activeIds = computed(() => override.value ?? baseIds.value);
const shown = computed(() => chips.value.filter((p) => activeIds.value.has(p.id)));
const ci = computed(() => ciPick.value ?? shown.value.length <= 6);

function toggle(id: string) {
  const s = new Set(activeIds.value);
  if (!s.delete(id)) s.add(id);
  override.value = s;
}

function ratio(r: number): string {
  return (r >= 100 ? r.toFixed(0) : r >= 10 ? r.toFixed(1) : r.toFixed(3)) + '×';
}

const series = computed<LineSeries[]>(() =>
  shown.value.map((p) => ({
    key: p.id,
    label: p.label,
    color: colorFor([], p.a),
    segments: splitSegments(
      p.points.map((pt) => ({
        digits: pt.digits,
        v: pt.median,
        lo: pt.ci95_low,
        hi: pt.ci95_high,
      })),
      (pt) => pt.v > 0,
      null,
    ),
  })),
);

function tipFor(d: number) {
  const rows = shown.value.flatMap((p) => {
    const pt = p.points.find((x) => x.digits === d);
    return pt
      ? [
          `${p.label}: ${ratio(pt.median)}  95% CI [${ratio(pt.ci95_low)}, ${ratio(pt.ci95_high)}]  n=${pt.n}`,
        ]
      : [];
  });
  return rows.length ? { title: d + ' digits · time(a) ÷ time(b)', rows } : null;
}
</script>

<template>
  <div>
    <div class="mb-10 flex flex-wrap items-center gap-12">
      <div>
        <div class="text-16 mb-2 font-semibold">Paired variant comparison</div>
        <div class="text-13 text-dim m-0">
          Median per-vector time ratio a ÷ b (inner time) · below 1.0× the first variant is faster ·
          shaded band is the bootstrap 95% CI (vectors resampled, repeats kept together)
        </div>
      </div>
      <div class="flex-auto"></div>
      <div class="flex flex-wrap items-center gap-8">
        <button class="btn" :class="{ 'btn-active': ci }" @click="ciPick = !ci">95% CI band</button>
        <select v-model="family" aria-label="Language family">
          <option value="key">All (key pairs)</option>
          <option v-for="f in families" :key="f" :value="f">{{ familyLabel(f) }}</option>
        </select>
      </div>
    </div>

    <div class="mb-10 flex flex-wrap gap-6">
      <button
        v-for="p in chips"
        :key="p.id"
        class="btn text-12 inline-flex items-center gap-6"
        :class="{ 'btn-active': activeIds.has(p.id) }"
        :aria-pressed="activeIds.has(p.id)"
        @click="toggle(p.id)"
      >
        <span
          class="inline-block size-9 rounded-full"
          :style="{ background: colorFor([], p.a) }"
        ></span
        >{{ p.label }}
      </button>
    </div>

    <DigitsLineChart
      :series="series"
      scale="log"
      :fmt-tick="ratio"
      y-label="time(a) ÷ time(b) (log)"
      :ref-lines="[1]"
      :bands="ci"
      :tip-for="tipFor"
      show-break
    />
    <p class="text-12 text-faint m-0 mt-8">
      The dashed line is 1.0× (no difference). Each point is the median of per-vector ratios at that
      digit count; n is the number of vectors paired.
    </p>
  </div>
</template>
