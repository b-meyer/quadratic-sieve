<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { linearScale, logScale, polyline } from '../../chart';
import type { Run, SweepDoc } from '../../metrics';
import { fmtRatio, langColors } from '../../metrics';
import { langLabel, preferredBaseline, runtimeView } from '../../runtimes';
import type { Metric, Source } from '../../sweepData';
import { activeLangs, describeTiers, ratioSeries, samplesFor } from '../../sweepData';

const props = defineProps<{
  run: Run | null;
  sweep: SweepDoc | null;
  langs: string[];
  source: Source;
  metric: Metric;
  /**
   * Hide the Min–max band and Baseline controls and use the plain-English title/subtitle (Home,
   * non-Detailed mode).
   */
  hideControls?: boolean;
}>();

const W = 860,
  H = 340;
const M = { l: 68, r: 16, t: 14, b: 46 };
const plotW = W - M.l - M.r;
const plotH = H - M.t - M.b;

const colors = computed(() => langColors(props.langs));
const data = computed(() => samplesFor(props.source, props.langs, props.run, props.sweep));
const shown = computed(() => activeLangs(props.langs, data.value));

// Shaded per-bucket min-max band of paired ratios, toggled like the Scaling chart; off by default.
const showBand = ref(false);
const baseline = ref<string>('');
// Single-language drill-down (e.g. "C# only") starts on the oldest runtime (.NET 8) so the chart reads as the
// .NET 8 -> 9 -> 10 -> 11 speed-up curve; otherwise keep the user's pick while it is still shown.
watch(runtimeView, () => {
  const p = preferredBaseline(shown.value, runtimeView.value);
  if (p) baseline.value = p;
});
watch(
  shown,
  (s) => {
    if (!s.includes(baseline.value))
      baseline.value = preferredBaseline(s, runtimeView.value) ?? s[0] ?? '';
  },
  { immediate: true },
);
const others = computed(() => shown.value.filter((l) => l !== baseline.value));

const tiers = computed(() => (props.source === 'warm' ? props.sweep?.tiers : undefined));
const series = computed(() =>
  Object.fromEntries(
    others.value.map((l) => [
      l,
      ratioSeries(data.value[l], data.value[baseline.value] ?? [], props.metric, tiers.value),
    ]),
  ),
);
// Ratios exist only where both languages solved a vector, i.e. up to the highest common digit bucket.
const commonTop = computed(() =>
  Math.max(0, ...others.value.flatMap((l) => series.value[l].map((p) => p.digits))),
);
const ceilings = computed(() =>
  shown.value.map((l) => ({ lang: l, top: Math.max(0, ...data.value[l].map((s) => s.digits)) })),
);

const digitsDomain = computed(() => {
  let lo = Infinity,
    hi = 0;
  for (const l of others.value)
    for (const p of series.value[l]) {
      lo = Math.min(lo, p.digits);
      hi = Math.max(hi, p.digits);
    }
  if (!Number.isFinite(lo)) return [0, 1] as const;
  return lo === hi ? ([lo - 1, hi + 1] as const) : ([lo, hi] as const);
});
// Log axis fitted to the plotted data (median lines and min-max bands) instead of a range symmetric around 1x,
// so a view whose ratios all sit far from 1x (e.g. C at 20x-80x) doesn't waste most of the plot height.
const dataExtent = computed(() => {
  let lo = Infinity,
    hi = 0;
  for (const l of others.value)
    for (const p of series.value[l]) {
      // Bands only widen the axis while they are shown, so hidden bands never bloat the range.
      for (const v of showBand.value ? [p.min, p.med, p.max] : [p.med])
        if (v > 0 && Number.isFinite(v)) {
          lo = Math.min(lo, v);
          hi = Math.max(hi, v);
        }
    }
  return Number.isFinite(lo) && hi > 0 ? ([lo, hi] as const) : ([0.5, 2] as const);
});
const yDomain = computed(() => {
  const [lo, hi] = dataExtent.value;
  const lLo = Math.log(lo),
    lHi = Math.log(hi);
  // Symmetric multiplicative padding: ~14% of the data's log span on each side, at least x1.06.
  const pad = Math.max((lHi - lLo) * 0.14, Math.log(1.06));
  return [Math.exp(lLo - pad), Math.exp(lHi + pad)] as const;
});
const showOne = computed(() => yDomain.value[0] <= 1 && 1 <= yDomain.value[1]);
const x = computed(() => linearScale(digitsDomain.value[0], digitsDomain.value[1], M.l, W - M.r));
const y = computed(() => logScale(yDomain.value[0], yDomain.value[1], M.t + plotH, M.t));
/**
 * Percent labels, symmetric on the log axis: the baseline is 0%, a runtime k times faster is
 * +(k-1)*100%, and one k times slower is -(k-1)*100% (time ratio = time(language) / time(baseline);
 * below 1 is faster).
 */
function pctValue(ratio: number): number {
  if (Math.abs(ratio - 1) < 1e-9) return 0;
  return ratio < 1 ? (1 / ratio - 1) * 100 : -(ratio - 1) * 100;
}
function fmtPct(ratio: number): string {
  const v = pctValue(ratio);
  if (Math.abs(v) < 0.5) return '0%';
  const sign = v > 0 ? '+' : '\u2212';
  const k = v > 0 ? 1 / ratio : ratio; // factor faster / slower than the baseline
  // 2x and beyond: signed multiplier (+2x, -5x, +10x); under 2x: whole-integer percent.
  if (k >= 2 - 1e-9) {
    const r = Math.abs(k - Math.round(k)) < 0.05 ? Math.round(k) : Number(k.toFixed(1));
    return sign + r.toLocaleString() + '\u00d7';
  }
  return sign + Math.round(Math.abs(v)) + '%';
}
// Round steps: whole percents under 2x, then multipliers 2x, 5x, 10x, ...; each on the faster and slower side.
const PCT_STEPS = [1, 2, 5, 10, 20, 25, 50];
const MULT_STEPS = [2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000];
const yTicks = computed(() => {
  const [lo, hi] = yDomain.value;
  const inside = (t: number) => t >= lo * 0.999 && t <= hi * 1.001;
  const cand: number[] = [];
  for (const p of PCT_STEPS) cand.push(1 / (1 + p / 100), 1 + p / 100);
  for (const m of MULT_STEPS) cand.push(1 / m, m);
  cand.push(1);
  const all = cand.filter(inside).sort((a, b) => a - b);
  // Keep ticks at least ~24px apart so labels don't crowd. When the baseline is in view its 0% tick is kept,
  // and neighbours closer than the gap to it are dropped instead.
  const zero = all.findIndex((t) => Math.abs(t - 1) < 1e-9);
  for (const minGap of [24, 36, 48]) {
    let out: number[];
    if (zero >= 0) {
      out = [1];
      for (let i = zero + 1; i < all.length; i++)
        if (Math.abs(y.value(all[i]) - y.value(out[out.length - 1])) >= minGap) out.push(all[i]);
      const down: number[] = [];
      let prev = 1;
      for (let i = zero - 1; i >= 0; i--)
        if (Math.abs(y.value(all[i]) - y.value(prev)) >= minGap) {
          down.push(all[i]);
          prev = all[i];
        }
      out = [...down.reverse(), ...out];
    } else {
      out = [];
      for (const t of all)
        if (!out.length || Math.abs(y.value(t) - y.value(out[out.length - 1])) >= minGap)
          out.push(t);
    }
    if (out.length <= 9) return out;
  }
  return all;
});
const xTicks = computed(() => {
  const [lo, hi] = digitsDomain.value;
  // Quick bench: tick exactly the sparse anchor digits (every-other-digit ticks would miss odd anchors such as 39d).
  const anchors =
    props.source === 'warm'
      ? props.sweep?.anchor_digits?.filter((d) => d >= lo && d <= hi)
      : undefined;
  if (anchors?.length) return anchors;
  return Array.from({ length: hi - lo + 1 }, (_, i) => lo + i).filter(
    (d) => d === lo || d === hi || d % 2 === 0,
  );
});

function band(l: string): string {
  const s = series.value[l];
  return polyline([
    ...s.map((p) => [x.value(p.digits), y.value(p.max)] as [number, number]),
    ...[...s].reverse().map((p) => [x.value(p.digits), y.value(p.min)] as [number, number]),
  ]);
}
function line(l: string): string {
  return polyline(series.value[l].map((p) => [x.value(p.digits), y.value(p.med)]));
}

// Crossover: a digit count where a language's median ratio passes through 1.0x.
// Close siblings (e.g. .NET 8 vs 9 vs 10 vs 11) oscillate around 1.0x; only mark a handful of real crossovers.
const MAX_MARKED = 3;
const markedCrossovers = computed(() =>
  crossovers.value.length > MAX_MARKED ? [] : crossovers.value,
);
const crossovers = computed(() => {
  const out: { lang: string; at: number }[] = [];
  for (const l of others.value) {
    const s = series.value[l];
    for (let i = 1; i < s.length; i++) {
      const a = s[i - 1].med,
        b = s[i].med;
      if ((a - 1) * (b - 1) < 0)
        out.push({
          lang: l,
          at:
            s[i - 1].digits + (Math.log(1 / a) / Math.log(b / a)) * (s[i].digits - s[i - 1].digits),
        });
    }
  }
  return out;
});
const summary = computed(() =>
  others.value.map((l) => {
    const s = series.value[l];
    if (!s.length) return { lang: l, text: 'no overlapping vectors' };
    const meds = s.map((p) => p.med);
    const lo = Math.min(...meds),
      hi = Math.max(...meds);
    const rel = (r: number) =>
      Math.abs(r - 1) < 0.01
        ? 'about the same speed'
        : r < 1
          ? fmtRatio(1 / r) + ' faster'
          : fmtRatio(r) + ' slower';
    return {
      lang: l,
      text: `from ${rel(lo)} to ${rel(hi)} (than ${langLabel(baseline.value)}, median per digit bucket, ${s[0].digits}–${s[s.length - 1].digits}d)`,
    };
  }),
);

interface Tip {
  show: boolean;
  x: number;
  y: number;
  title: string;
  rows: string[];
}
const tip = ref<Tip>({ show: false, x: 0, y: 0, title: '', rows: [] });
function onEnter(
  e: MouseEvent,
  l: string,
  p: { digits: number; med: number; min: number; max: number; count: number; raw: number },
) {
  const runs =
    p.raw === p.count
      ? `${p.raw} paired vector${p.raw > 1 ? 's' : ''}`
      : `${p.raw} paired runs (trimmed ${p.count})`;
  tip.value = {
    show: true,
    x: e.clientX,
    y: e.clientY,
    title: `${langLabel(l)} / ${langLabel(baseline.value)} · ${p.digits} digits`,
    rows: [
      `median ${fmtPct(p.med)} (${fmtRatio(p.med)})`,
      `range ${fmtPct(p.max)} – ${fmtPct(p.min)}`,
      runs,
    ],
  };
}
function onMove(e: MouseEvent) {
  tip.value.x = e.clientX;
  tip.value.y = e.clientY;
}
// Leaving Detailed mode on Home: snap back to no band and the default baseline.
watch(
  () => props.hideControls,
  (hidden) => {
    if (!hidden) return;
    showBand.value = false;
    baseline.value = preferredBaseline(shown.value, runtimeView.value) ?? shown.value[0] ?? '';
  },
);
</script>

<template>
  <div class="card">
    <div class="row" style="margin-bottom: 10px">
      <div>
        <div class="card-title">
          <template v-if="hideControls"
            >Speed relative to {{ baseline ? langLabel(baseline) : 'baseline' }}</template
          >
          <template v-else
            >Relative speed: time(language) ÷ time({{
              baseline ? langLabel(baseline) : 'baseline'
            }})</template
          >
        </div>
        <div v-if="hideControls" class="card-sub sr-line" style="margin: 0">
          + % is faster and − % is slower than the baseline (0%) · crossovers show where a language
          overtakes
        </div>
        <div v-else class="card-sub sr-line" style="margin: 0">
          Paired per vector, median per digit count<template v-if="showBand"
            >, shaded min–max</template
          >
          · + % is faster and − % is slower than the baseline (0%) · crossovers show where a
          language overtakes
        </div>
      </div>
      <div class="spacer"></div>
      <div
        class="controls"
        :class="{ 'controls-hidden': hideControls }"
        :aria-hidden="hideControls || undefined"
        :inert="hideControls || undefined"
      >
        <button :class="{ active: showBand }" @click="showBand = !showBand">Min–max band</button>
        <span class="label">Baseline</span>
        <select v-model="baseline">
          <option v-for="l in shown" :key="l" :value="l">{{ langLabel(l) }}</option>
        </select>
      </div>
    </div>

    <svg
      v-if="others.length && series[others[0]]?.length"
      class="chart-svg"
      :viewBox="`0 0 ${W} ${H}`"
      @mousemove="onMove"
      @mouseleave="tip.show = false"
    >
      <rect
        :x="M.l"
        :y="M.t"
        :width="plotW"
        :height="Math.max(0, Math.min(y(1), M.t + plotH) - M.t)"
        fill="var(--fail)"
        opacity="0.04"
      />
      <rect
        :x="M.l"
        :y="Math.max(M.t, Math.min(y(1), M.t + plotH))"
        :width="plotW"
        :height="Math.max(0, M.t + plotH - Math.max(M.t, Math.min(y(1), M.t + plotH)))"
        fill="var(--pass)"
        opacity="0.05"
      />
      <line
        v-for="t in yTicks"
        :key="'g' + t"
        class="grid-line"
        :x1="M.l"
        :x2="W - M.r"
        :y1="y(t)"
        :y2="y(t)"
      />
      <text
        v-for="t in yTicks"
        :key="'yt' + t"
        class="axis-text"
        :x="M.l - 8"
        :y="y(t) + 3"
        text-anchor="end"
      >
        {{ fmtPct(t) }}
      </text>
      <text
        v-for="t in xTicks"
        :key="'xt' + t"
        class="axis-text"
        :x="x(t)"
        :y="M.t + plotH + 16"
        text-anchor="middle"
      >
        {{ t }}
      </text>
      <text class="axis-title" :x="M.l + plotW / 2" :y="H - 6" text-anchor="middle">
        digits of N
      </text>
      <text
        class="axis-title"
        :x="-(M.t + plotH / 2)"
        :y="13"
        transform="rotate(-90)"
        text-anchor="middle"
      >
        speed vs baseline (log)
      </text>
      <text class="axis-text" :x="W - M.r - 6" :y="M.t + 12" text-anchor="end">
        &#9650; slower than {{ langLabel(baseline) }}
      </text>
      <text class="axis-text" :x="W - M.r - 6" :y="M.t + plotH - 6" text-anchor="end">
        &#9660; faster than {{ langLabel(baseline) }}
      </text>
      <line class="axis-line" :x1="M.l" :x2="M.l" :y1="M.t" :y2="M.t + plotH" />
      <line class="axis-line" :x1="M.l" :x2="W - M.r" :y1="M.t + plotH" :y2="M.t + plotH" />
      <template v-if="showOne">
        <line
          :x1="M.l"
          :x2="W - M.r"
          :y1="y(1)"
          :y2="y(1)"
          :stroke="colors[baseline]"
          stroke-width="2"
          stroke-dasharray="6 4"
        />
        <text
          :x="W - M.r - 6"
          :y="y(1) - 6"
          text-anchor="end"
          class="axis-title"
          style="fill: var(--text)"
        >
          0% = {{ langLabel(baseline) }}
        </text>
      </template>

      <template v-for="l in others" :key="l">
        <polygon v-if="showBand" :points="band(l)" :fill="colors[l]" opacity="0.16" />
        <polyline
          :points="line(l)"
          fill="none"
          :stroke="colors[l]"
          stroke-width="2.2"
          stroke-linejoin="round"
        />
        <circle
          v-for="p in series[l]"
          :key="l + p.digits"
          :cx="x(p.digits)"
          :cy="y(p.med)"
          r="3.2"
          :fill="colors[l]"
          stroke="var(--panel)"
          stroke-width="1.2"
          @mouseenter="onEnter($event, l, p)"
        />
      </template>
      <g v-for="c in markedCrossovers" :key="c.lang + c.at">
        <line
          :x1="x(c.at)"
          :x2="x(c.at)"
          :y1="M.t"
          :y2="M.t + plotH"
          stroke="var(--xfail)"
          stroke-dasharray="3 3"
        />
        <text :x="x(c.at) + 4" :y="M.t + 24" class="axis-title" style="fill: var(--xfail)">
          crossover ≈ {{ c.at.toFixed(1) }}d
        </text>
      </g>
    </svg>
    <div v-else-if="shown.length === 1" class="empty single">
      <span class="dot" :style="{ background: colors[shown[0]] }"></span>
      <b class="mono">{{ langLabel(shown[0]) }}</b> is the only series in this view, so there is
      nothing to compare it against. Its speed relative to itself is <b>1.00×</b> at every digit
      count — pick <i>All</i>, <i>Best</i> or <i>Avg</i> to compare runtimes.
    </div>
    <div v-else class="empty">
      Need at least two languages with overlapping vectors{{
        source === 'warm' ? ' (python3 core/sweep.py --record)' : ''
      }}.
    </div>

    <div class="legend" style="flex-direction: column; gap: 4px">
      <span v-for="s in summary" :key="s.lang" class="legend-item" style="cursor: default"
        ><span class="dot" :style="{ background: colors[s.lang] }"></span
        ><b class="mono">{{ langLabel(s.lang) }}</b> {{ s.text }}</span
      >
      <span
        v-if="others.length && commonTop"
        class="legend-item"
        style="cursor: default; color: var(--text-faint)"
      >
        plotted up to {{ commonTop }}d, the highest digit count both languages solved<template
          v-if="source === 'warm'"
        >
          (ceilings:
          <template v-for="(c, i) in ceilings" :key="c.lang"
            ><template v-if="i"> · </template>{{ langLabel(c.lang) }} {{ c.top }}d</template
          >)</template
        >
      </span>
      <span
        v-if="crossovers.length > MAX_MARKED"
        class="legend-item"
        style="cursor: default; color: var(--text-faint)"
        >{{ crossovers.length }} crossings of 1.0×: these runtimes trade places within run-to-run
        noise, so crossover markers are hidden</span
      >
      <span
        v-if="others.length && !crossovers.length"
        class="legend-item"
        style="cursor: default; color: var(--text-faint)"
        >no crossover: the ordering never flips across the measured digit range</span
      >
    </div>

    <div v-if="!hideControls && source === 'warm' && sweep?.tiers" class="method-note">
      {{ sweep.anchor_digits?.length ? 'Quick bench anchors' : 'Tiers' }}:
      {{ describeTiers(sweep.tiers) }}.<template v-if="sweep.tiers.some((t) => t.trim)">
        Trimmed buckets drop the fastest and slowest paired ratio.</template
      >
    </div>

    <div
      v-if="tip.show"
      class="tooltip"
      :style="{ left: tip.x + 14 + 'px', top: tip.y + 14 + 'px' }"
    >
      <div class="t-title">{{ tip.title }}</div>
      <div v-for="r in tip.rows" :key="r" class="t-row">{{ r }}</div>
    </div>
  </div>
</template>
<style scoped>
.empty.single {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  flex-wrap: wrap;
}
</style>

<style scoped>
.sr-line {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
/* Controls stay in the layout (invisible) while hidden so toggling them never changes the header
   height on desktop. */
.controls-hidden {
  visibility: hidden;
  pointer-events: none;
}
/* Methodology note (Detailed only), placed below the legend so the chart itself never moves. */
.method-note {
  margin-top: 8px;
  font-size: 12px;
  color: var(--text-faint);
}
@media (max-width: 900px) {
  .sr-line {
    white-space: normal;
  }
  .controls-hidden {
    display: none;
  }
}
</style>
