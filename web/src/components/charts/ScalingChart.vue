<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import {
  PARAM_TABLE_MIN_DIGITS,
  linearScale,
  logScale,
  logTicks,
  niceTicks,
  polyline,
} from '../../chart';
import { fmtMem } from '../../lib/maxData';
import type { Run, SweepDoc } from '../../metrics';
import { fmtMs, langColors } from '../../metrics';
import { langLabel } from '../../runtimes';
import type { Metric, Source } from '../../sweepData';
import {
  activeLangs,
  bucketize,
  describeTiers,
  geomean,
  lnShape,
  medianOf,
  recordedBuckets,
  samplesFor,
} from '../../sweepData';
import { fmtCi, fmtPct, fmtTimeTick, timeUnit } from '../../units';

const props = defineProps<{
  run: Run | null;
  sweep: SweepDoc | null;
  langs: string[];
  source: Source;
  metric: Metric;
  /**
   * Hide the Log/Linear, Min–max band, Theory and Best fit controls and lock them to the simple
   * preset: Log scale, Theory on, Min–max band off, Best fit off (Home, non-Detailed mode).
   */
  hideControls?: boolean;
}>();

const W = 860,
  H = 380;
const M = { l: 58, r: 16, t: 14, b: 46 };
const plotW = W - M.l - M.r;
const plotH = H - M.t - M.b;

const yMode = ref<'log' | 'linear'>('log');
const showBand = ref(false);
const showTheory = ref(true);
const showFit = ref(!props.hideControls);
const colors = computed(() => langColors(props.langs));

const data = computed(() => samplesFor(props.source, props.langs, props.run, props.sweep));
const shown = computed(() => activeLangs(props.langs, data.value));
const tiers = computed(() => (props.source === 'warm' ? props.sweep?.tiers : undefined));
const series = computed(() =>
  Object.fromEntries(
    shown.value.map((l) => [l, bucketize(data.value[l], props.metric, tiers.value)]),
  ),
);

/**
 * Recorded 95% CI per digit bucket (schema v2 sweeps), keyed by language.
 */
const intervals = computed(() =>
  Object.fromEntries(
    shown.value.map((l) => [
      l,
      recordedBuckets(props.source === 'warm' ? props.sweep : null, l, props.metric),
    ]),
  ),
);
const hasCi = computed(() => shown.value.some((l) => intervals.value[l].size > 0));

/**
 * The plotted CI bar of one bucket: x and clamped y pixel ends, or null without a recorded CI.
 */
function ciBar(l: string, digits: number): { x: number; y1: number; y2: number } | null {
  const st = intervals.value[l].get(digits);
  if (!st) return null;
  return {
    x: x.value(digits),
    y1: y.value(Math.max(st.ci95_high!, yLo.value)),
    y2: y.value(Math.max(st.ci95_low!, yLo.value)),
  };
}

// Warm sweep: the digit bucket where a language first exceeded the per-vector timeout (null for cold / no cutoff).
const timeoutS = computed(() => props.sweep?.timeout_s ?? 20);
const cutoffs = computed(() =>
  props.source !== 'warm'
    ? []
    : shown.value.flatMap((l) => {
        const d = props.sweep?.languages[l]?.cutoff_digits;
        return d != null
          ? [{ lang: l, digits: d, solved: series.value[l].find((b) => b.digits === d)?.raw ?? 0 }]
          : [];
      }),
);

const digitsDomain = computed(() => {
  let lo = Infinity,
    hi = 0;
  for (const l of shown.value)
    for (const b of series.value[l]) {
      lo = Math.min(lo, b.digits);
      hi = Math.max(hi, b.digits);
    }
  for (const c of cutoffs.value) hi = Math.max(hi, c.digits);
  if (!Number.isFinite(lo)) return [0, 1] as const;
  return lo === hi ? ([lo - 1, hi + 1] as const) : ([lo, hi] as const);
});
const range = computed(() => {
  let lo = Infinity,
    hi = 0;
  for (const l of shown.value)
    for (const b of series.value[l]) {
      lo = Math.min(lo, b.min);
      hi = Math.max(hi, b.max);
    }
  if (cutoffs.value.length) hi = Math.max(hi, timeoutS.value * 1000);
  return Number.isFinite(lo) ? { lo, hi } : { lo: 0.001, hi: 1 };
});

interface RefPoint {
  digits: number;
  med: number;
}

/**
 * Representative series of the currently shown data: the single shown series' bucket medians, or,
 * with several series, the per-digit geometric mean of the bucket medians of the shown series that
 * have that digit.
 */
const representative = computed<RefPoint[]>(() => {
  const by = new Map<number, number[]>();
  for (const l of shown.value)
    for (const b of series.value[l])
      if (b.med > 0) (by.get(b.digits) ?? by.set(b.digits, []).get(b.digits)!).push(b.med);
  return [...by.entries()]
    .sort((a, b) => a[0] - b[0])
    .map(([digits, v]) => ({ digits, med: geomean(v) }));
});
const repLabel = computed(() =>
  shown.value.length === 1
    ? langLabel(shown.value[0])
    : 'geomean of ' + shown.value.length + ' shown series',
);

/**
 * Regime 1, guard floor (d <= 4): geomean of the representative buckets at <= 4 digits, or NaN when
 * none exist.
 */
const guardFloorMs = computed(() => {
  const g = representative.value.filter((p) => p.digits <= 4);
  return g.length ? geomean(g.map((p) => p.med)) : NaN;
});

/**
 * Regime 2, SIQS setup floor (5 <= d <= 18): excludes the tiny guard buckets so they don't drag the
 * plateau down. Falls back to the lowest 2 buckets above 4d, then the lowest 2 buckets overall.
 */
const setupFloorMs = computed(() => {
  const pts = representative.value;
  if (!pts.length) return NaN;
  const mid = pts.filter((p) => p.digits >= 5 && p.digits <= 18);
  if (mid.length) return geomean(mid.map((p) => p.med));
  const above = pts.filter((p) => p.digits > 4);
  return geomean((above.length ? above : pts).slice(0, 2).map((p) => p.med));
});

function halfSteps(lo: number, hi: number): number[] {
  const out: number[] = [];
  for (let d = lo; d <= hi + 1e-9; d += 0.5) out.push(Math.round(d * 2) / 2);
  return out;
}

/**
 * Anchors c on the sieve-dominated tail of `pts`: points >= 28d when at least 2 exist and the data
 * reaches 28d, otherwise the top 3 buckets.
 */
function anchorC(pts: RefPoint[]): { c: number; tailLabel: string } {
  const maxD = pts[pts.length - 1].digits;
  let tail = pts.filter((p) => p.digits >= 28);
  let tailLabel = 'tail ≥28d';
  if (maxD < 28 || tail.length < 2) {
    tail = pts.slice(-3);
    tailLabel = 'top ' + tail.length + ' buckets';
  }
  return { c: geomean(tail.map((p) => p.med / lnShape(p.digits))), tailLabel };
}

/**
 * Bisects for the digit count in (a, b) where c * L_N crosses `floor`, or null when it doesn't.
 */
function findKnee(c: number, floor: number, a: number, b: number): number | null {
  if (!(a < b && c * lnShape(a) < floor && c * lnShape(b) > floor)) return null;
  for (let i = 0; i < 60; i++) {
    const m = (a + b) / 2;
    if (c * lnShape(m) < floor) a = m;
    else b = m;
  }
  return (a + b) / 2;
}

// Curve 1: piecewise theory.
//  - with guard buckets (d <= 4): flat guard floor -> step up at 5d -> max(setup floor, c * L_N[1/2, 1]);
//  - otherwise: max(setup floor, c * L_N[1/2, 1]);
//  - when the data spans PARAM_TABLE_MIN_DIGITS (>= 2 buckets on each side), c is anchored separately
//    below it (v3 formula) and from it up (parameter table), with one more step at that break.
// c is anchored on the sieve-dominated tail.
const theory = computed(() => {
  const pts = representative.value;
  const floor = setupFloorMs.value;
  if (pts.length < 2 || !(floor > 0)) return null;
  const [lo, hi] = digitsDomain.value;
  const below = pts.filter((p) => p.digits < PARAM_TABLE_MIN_DIGITS);
  const above = pts.filter((p) => p.digits >= PARAM_TABLE_MIN_DIGITS);
  const split =
    below.length >= 2 &&
    above.length >= 2 &&
    lo < PARAM_TABLE_MIN_DIGITS &&
    hi >= PARAM_TABLE_MIN_DIGITS;
  const lowAnchor = anchorC(split ? below : pts);
  const c = lowAnchor.c;
  const tailLabel = lowAnchor.tailLabel;
  if (!(c > 0)) return null;
  const cHi = split ? geomean(above.slice(-3).map((p) => p.med / lnShape(p.digits))) : c;
  if (!(cHi > 0)) return null;
  const guard = guardFloorMs.value;
  const hasGuard = guard > 0 && lo <= 4 && hi >= 5;
  const cAt = (d: number) => (split && d >= PARAM_TABLE_MIN_DIGITS ? cHi : c);
  const upper = (d: number) => Math.max(floor, cAt(d) * lnShape(d));
  const from = hasGuard ? 5.5 : lo;
  const upTo = split ? PARAM_TABLE_MIN_DIGITS - 1 : hi;
  let curve: { digits: number; ms: number }[];
  if (hasGuard) {
    curve = [{ digits: lo, ms: guard }];
    if (lo < 4) curve.push({ digits: 4, ms: guard });
    curve.push({ digits: 5, ms: upper(5) });
  } else {
    curve = [];
  }
  curve.push(...halfSteps(from, upTo).map((d) => ({ digits: d, ms: upper(d) })));
  if (split) {
    curve.push(...halfSteps(PARAM_TABLE_MIN_DIGITS, hi).map((d) => ({ digits: d, ms: upper(d) })));
  }
  // Knee: where c * L_N crosses the setup floor (bisection), searched from 5d when guard buckets exist.
  const klo = hasGuard ? Math.max(lo, 5) : lo;
  const knee =
    findKnee(c, floor, klo, split ? PARAM_TABLE_MIN_DIGITS - 1 : hi) ??
    (split ? findKnee(cHi, floor, PARAM_TABLE_MIN_DIGITS, hi) : null);
  return { c, tailLabel, knee, curve, hasGuard, guard, floor, split };
});

/**
 * X(d) = sqrt(ln N * ln ln N) for N = 10^d, the exponent of L_N[1/2, alpha].
 */
function lx(d: number): number {
  const lnN = d * Math.LN10;
  return Math.sqrt(lnN * Math.log(lnN));
}

// Curve 2: empirical best fit ln(ms) = b0 + alpha * x(d) (OLS) on the sieve-dominated tail of the representative series.
const fit = computed(() => {
  const pts = representative.value;
  let start = 24;
  let sel = pts.filter((p) => p.digits >= 24);
  if (sel.length < 3) {
    start = 12;
    sel = pts.filter((p) => p.digits >= 12);
  }
  if (sel.length < 3) {
    start = pts[0]?.digits ?? 0;
    sel = pts;
  }
  if (sel.length < 2) return null;
  const xs = sel.map((p) => lx(p.digits)),
    ys = sel.map((p) => Math.log(p.med));
  const n = sel.length;
  const mx = xs.reduce((a, v) => a + v, 0) / n,
    my = ys.reduce((a, v) => a + v, 0) / n;
  let sxx = 0,
    sxy = 0,
    syy = 0;
  for (let i = 0; i < n; i++) {
    sxx += (xs[i] - mx) ** 2;
    sxy += (xs[i] - mx) * (ys[i] - my);
    syy += (ys[i] - my) ** 2;
  }
  if (!(sxx > 0)) return null;
  const alpha = sxy / sxx,
    b0 = my - alpha * mx;
  let sse = 0;
  for (let i = 0; i < n; i++) sse += (ys[i] - (b0 + alpha * xs[i])) ** 2;
  const r2 = syy > 0 ? 1 - sse / syy : 1;
  const hi = digitsDomain.value[1];
  // Drawn across the whole plot domain (the regression itself stays fitted on the tail >= start); clipped to the plot box.
  const curve = halfSteps(digitsDomain.value[0], hi).map((d) => ({
    digits: d,
    ms: Math.exp(b0 + alpha * lx(d)),
  }));
  return { alpha, r2, start, n, curve };
});

const x = computed(() => linearScale(digitsDomain.value[0], digitsDomain.value[1], M.l, W - M.r));
const yLo = computed(() => (yMode.value === 'log' ? Math.max(range.value.lo / 1.8, 1e-4) : 0));
const yHi = computed(() => range.value.hi * (yMode.value === 'log' ? 1.6 : 1.05));
const y = computed(() =>
  yMode.value === 'log'
    ? logScale(yLo.value, yHi.value, M.t + plotH, M.t)
    : linearScale(0, yHi.value, M.t + plotH, M.t),
);
// Log axis: 1-2-5 ticks per decade (keeps a narrow range, like the cold wall times, readable).
const yTicks = computed(() => {
  if (yMode.value !== 'log') return niceTicks(0, yHi.value, 5);
  const decades = logTicks(yLo.value / 10, yHi.value * 10);
  const all = decades
    .flatMap((d) => [d, d * 2, d * 5])
    .filter((t) => t >= yLo.value * 0.999 && t <= yHi.value * 1.001);
  const major = all.filter((t) => Math.abs(Math.log10(t) - Math.round(Math.log10(t))) < 1e-9);
  return all.length > 14 ? major : all;
});
const xTicks = computed(() => {
  const [lo, hi] = digitsDomain.value;
  return Array.from({ length: hi - lo + 1 }, (_, i) => lo + i).filter(
    (d) => d === lo || d === hi || d % 2 === 0,
  );
});

function line(l: string): string {
  return polyline(
    series.value[l].map((b) => [x.value(b.digits), y.value(Math.max(b.med, yLo.value))]),
  );
}
function band(l: string): string {
  const s = series.value[l];
  const top = s.map(
    (b) => [x.value(b.digits), y.value(Math.max(b.max, yLo.value))] as [number, number],
  );
  const bot = [...s]
    .reverse()
    .map((b) => [x.value(b.digits), y.value(Math.max(b.min, yLo.value))] as [number, number]);
  return polyline([...top, ...bot]);
}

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
  b: {
    digits: number;
    med: number;
    mean: number;
    min: number;
    max: number;
    count: number;
    raw: number;
  },
) {
  const runs =
    b.raw === b.count
      ? `${b.raw} run${b.raw > 1 ? 's' : ''}`
      : `${b.raw} runs (trimmed ${b.count})`;
  const total = props.sweep?.languages[l]?.vectors.filter(
    (v) => v.digits === b.digits && v.status !== 'skipped',
  ).length;
  const partial =
    props.source === 'warm' && total != null && b.raw < total
      ? ` · only ${b.raw} of ${total} finished in ${timeoutS.value} s`
      : '';
  tip.value = {
    show: true,
    x: e.clientX,
    y: e.clientY,
    title: `${langLabel(l)} · ${b.digits} digits`,
    rows: [
      `median ${fmtMs(b.med)} · mean ${fmtMs(b.mean)}`,
      `min ${fmtMs(b.min)} · max ${fmtMs(b.max)}${b.min > 0 ? ` (${(b.max / b.min).toFixed(1)}× spread)` : ''}`,
      runs + partial,
      ...resourceRows(l, b.digits),
    ],
  };
}
/**
 * Schema v2 detail rows of a bucket: 95% CI, CPU time, utilisation and peak memory.
 */
function resourceRows(l: string, digits: number): string[] {
  const out: string[] = [];
  const st = intervals.value[l]?.get(digits);
  if (st) out.push(`95% CI of mean ${fmtCi(st.ci95_low, st.ci95_high)}`);
  const own = (data.value[l] ?? []).filter((s) => s.digits === digits);
  const cpu = medianOf(own, (s) => s.cpu);
  const rss = medianOf(own, (s) => s.rss);
  const wall = medianOf(own, (s) => s.wall);
  if (cpu != null)
    out.push(`CPU time ${fmtMs(cpu)}${wall ? ` · utilisation ${fmtPct(cpu / wall)}` : ''}`);
  if (rss != null) out.push(`peak memory ${fmtMem(rss)}`);
  return out;
}
function onCutoff(e: MouseEvent, c: { lang: string; digits: number; solved: number }) {
  tip.value = {
    show: true,
    x: e.clientX,
    y: e.clientY,
    title: `${langLabel(c.lang)} · ${c.digits} digits`,
    rows: [
      `exceeded the ${timeoutS.value} s per-vector timeout`,
      c.solved
        ? `${c.solved} vector${c.solved > 1 ? 's' : ''} in this bucket still finished`
        : 'no vector in this bucket finished',
      'higher digit counts were skipped',
    ],
  };
}
// Keep the tooltip on screen at the wide top end: flip it to the left of the cursor near the right edge.
const tipStyle = computed(() => {
  const flip = tip.value.x > window.innerWidth - 300;
  return {
    left: tip.value.x + (flip ? -14 : 14) + 'px',
    top: tip.value.y + 14 + 'px',
    transform: flip ? 'translateX(-100%)' : 'none',
  };
});
function onMove(e: MouseEvent) {
  tip.value.x = e.clientX;
  tip.value.y = e.clientY;
}
const ylabel = computed(() =>
  props.metric === 'inner'
    ? `inner ${timeUnit.value} (in-process)`
    : props.source === 'warm'
      ? `wall ${timeUnit.value} (round trip)`
      : `wall ${timeUnit.value} (process)`,
);
// Leaving Detailed mode on Home: snap back to the simple preset.
watch(
  () => props.hideControls,
  (hidden) => {
    if (!hidden) return;
    yMode.value = 'log';
    showTheory.value = true;
    showBand.value = false;
    showFit.value = false;
  },
);
</script>

<template>
  <div>
    <div class="mb-10 flex flex-wrap items-center gap-12">
      <div>
        <div class="text-16 mb-2 font-semibold">Scaling: time vs digits of N</div>
        <div
          class="text-13 text-dim detail:hidden m-0 overflow-hidden text-ellipsis whitespace-nowrap max-[901px]:whitespace-normal"
        >
          Median time per number size ({{ yMode }} scale)
        </div>
        <div
          class="text-13 text-dim detail:block m-0 hidden overflow-hidden text-ellipsis whitespace-nowrap max-[901px]:whitespace-normal"
        >
          Median per digit count<template v-if="showBand">, shaded min–max</template
          ><template v-if="hasCi">, bars show the 95% CI of the mean</template> ·
          {{
            source === 'warm'
              ? 'warm batch sweep'
              : 'cold conformance run (fresh process per vector)'
          }}
          · {{ metric }} time
        </div>
      </div>
      <div class="flex-auto"></div>
      <div
        class="flex flex-wrap items-center gap-8"
        :class="{ 'pointer-events-none invisible max-[901px]:hidden': hideControls }"
        :aria-hidden="hideControls || undefined"
        :inert="hideControls || undefined"
      >
        <div class="seg">
          <button class="btn" :class="{ 'btn-active': yMode === 'log' }" @click="yMode = 'log'">
            Log
          </button>
          <button
            class="btn"
            :class="{ 'btn-active': yMode === 'linear' }"
            @click="yMode = 'linear'"
          >
            Linear
          </button>
        </div>
        <button class="btn" :class="{ 'btn-active': showBand }" @click="showBand = !showBand">
          Min–max band
        </button>
        <button
          class="btn"
          :class="{ 'btn-active': showTheory }"
          title="Piecewise theory: low-N overhead floor, then c · L_N[½, 1] anchored on the sieve-dominated tail of the shown data"
          @click="showTheory = !showTheory"
        >
          Theory (piecewise)
        </button>
        <button
          class="btn"
          :class="{ 'btn-active': showFit }"
          title="Empirical best fit L_N[½, α]: OLS regression of ln(time) on √(ln N · ln ln N) over the tail of the shown data"
          @click="showFit = !showFit"
        >
          Best fit
        </button>
      </div>
    </div>

    <svg
      v-if="shown.length"
      class="block h-auto w-full overflow-visible"
      :viewBox="`0 0 ${W} ${H}`"
      @mousemove="onMove"
      @mouseleave="tip.show = false"
    >
      <defs>
        <clipPath id="scaling-plot-clip">
          <rect :x="M.l" :y="M.t" :width="plotW" :height="plotH" />
        </clipPath>
      </defs>
      <g class="stroke-grid stroke-1">
        <line v-for="t in yTicks" :key="'g' + t" :x1="M.l" :x2="W - M.r" :y1="y(t)" :y2="y(t)" />
      </g>
      <g class="fill-faint font-mono text-[10.5px]">
        <text v-for="t in yTicks" :key="'yt' + t" :x="M.l - 8" :y="y(t) + 3" text-anchor="end">
          {{ fmtTimeTick(t) }}
        </text>
        <text
          v-for="t in xTicks"
          :key="'xt' + t"
          :x="x(t)"
          :y="M.t + plotH + 16"
          text-anchor="middle"
        >
          {{ t }}
        </text>
      </g>
      <g class="fill-dim text-11 font-semibold">
        <text :x="M.l + plotW / 2" :y="H - 6" text-anchor="middle">digits of N</text>
        <text :x="-(M.t + plotH / 2)" :y="13" transform="rotate(-90)" text-anchor="middle">
          {{ ylabel }}
        </text>
      </g>
      <g class="stroke-line stroke-1">
        <line :x1="M.l" :x2="M.l" :y1="M.t" :y2="M.t + plotH" />
        <line :x1="M.l" :x2="W - M.r" :y1="M.t + plotH" :y2="M.t + plotH" />
      </g>

      <g v-for="c in cutoffs" :key="'co' + c.lang">
        <line
          :x1="x(c.digits)"
          :x2="x(c.digits)"
          :y1="M.t"
          :y2="M.t + plotH"
          :stroke="colors[c.lang]"
          stroke-width="1"
          stroke-dasharray="2 4"
          opacity="0.7"
        />
        <text
          :x="x(c.digits)"
          :y="y(timeoutS * 1000) + 5"
          text-anchor="middle"
          :style="{ fill: colors[c.lang], fontSize: '15px', fontWeight: 700, cursor: 'help' }"
          @mouseenter="onCutoff($event, c)"
        >
          ✕
        </text>
      </g>
      <template v-for="l in shown" :key="l">
        <polygon v-if="showBand" :points="band(l)" :fill="colors[l]" opacity="0.16" />
        <polyline
          :points="line(l)"
          fill="none"
          :stroke="colors[l]"
          stroke-width="2.2"
          stroke-linejoin="round"
        />
        <circle
          v-for="b in series[l]"
          :key="l + b.digits"
          :cx="x(b.digits)"
          :cy="y(Math.max(b.med, yLo))"
          r="3.2"
          :fill="colors[l]"
          stroke="var(--color-panel)"
          stroke-width="1.2"
          @mouseenter="onEnter($event, l, b)"
        />
        <template v-for="b in series[l]" :key="'ci' + l + b.digits">
          <g v-if="ciBar(l, b.digits)" :stroke="colors[l]" stroke-width="1.4" opacity="0.75">
            <line
              :x1="ciBar(l, b.digits)!.x"
              :x2="ciBar(l, b.digits)!.x"
              :y1="ciBar(l, b.digits)!.y1"
              :y2="ciBar(l, b.digits)!.y2"
            />
            <line
              :x1="ciBar(l, b.digits)!.x - 3"
              :x2="ciBar(l, b.digits)!.x + 3"
              :y1="ciBar(l, b.digits)!.y1"
              :y2="ciBar(l, b.digits)!.y1"
            />
            <line
              :x1="ciBar(l, b.digits)!.x - 3"
              :x2="ciBar(l, b.digits)!.x + 3"
              :y1="ciBar(l, b.digits)!.y2"
              :y2="ciBar(l, b.digits)!.y2"
            />
          </g>
        </template>
      </template>

      <!-- Reference curves drawn last so they sit on top of the runtime lines; pointer-events none keeps data-dot hover working. -->
      <g pointer-events="none" clip-path="url(#scaling-plot-clip)">
        <template v-if="showTheory && theory">
          <polyline
            :points="polyline(theory.curve.map((p) => [x(p.digits), y(p.ms)]))"
            fill="none"
            stroke="var(--color-panel)"
            stroke-width="5"
            stroke-linejoin="round"
            opacity="0.9"
          />
          <polyline
            :points="polyline(theory.curve.map((p) => [x(p.digits), y(p.ms)]))"
            fill="none"
            stroke="var(--color-fg)"
            stroke-width="2.4"
            stroke-dasharray="6 4"
            stroke-linejoin="round"
          />
        </template>
        <template v-if="showFit && fit">
          <polyline
            :points="polyline(fit.curve.map((p) => [x(p.digits), y(p.ms)]))"
            fill="none"
            stroke="var(--color-panel)"
            stroke-width="5.2"
            stroke-linecap="round"
            opacity="0.9"
          />
          <polyline
            :points="polyline(fit.curve.map((p) => [x(p.digits), y(p.ms)]))"
            fill="none"
            stroke="var(--color-accent)"
            stroke-width="2.8"
            stroke-dasharray="1.5 4"
            stroke-linecap="round"
          />
        </template>
      </g>
    </svg>
    <div v-else class="text-13 text-faint p-24 text-center">
      No {{ source }} timings recorded{{
        source === 'warm' ? ' — run python3 core/sweep.py --record' : ''
      }}.
    </div>

    <div
      class="text-12 text-dim mt-10 flex flex-wrap gap-14 select-none *:inline-flex *:items-center *:gap-6"
    >
      <span v-for="l in shown" :key="l" class="cursor-pointer"
        ><span class="inline-block size-9 rounded-full" :style="{ background: colors[l] }"></span>
        {{ langLabel(l) }}</span
      >
      <span v-for="c in cutoffs" :key="'lg' + c.lang" class="cursor-default"
        ><b :style="{ color: colors[c.lang] }">✕</b> {{ langLabel(c.lang) }} ceiling:
        {{ sweep?.languages[c.lang]?.max_digits_solved ?? '?' }}d, timed out at
        {{ c.digits }}d</span
      >
      <span
        v-if="showTheory && theory"
        class="cursor-default"
        :title="
          'Representative series: ' +
          repLabel +
          (theory.hasGuard ? ' · guard floor ' + fmtMs(theory.guard) : '') +
          ' · setup floor ' +
          fmtMs(theory.floor)
        "
        ><svg width="22" height="8">
          <line
            x1="0"
            x2="22"
            y1="4"
            y2="4"
            stroke="var(--color-fg)"
            stroke-width="2.4"
            stroke-dasharray="6 4"
          />
        </svg>
        <template v-if="hideControls">Theoretical growth curve</template>
        <template v-else
          >Theory: <template v-if="theory.hasGuard">guards ≤4d → setup floor</template
          ><template v-else>piecewise floor</template> → L<sub>N</sub>[½, 1] ({{ theory.tailLabel
          }}<template v-if="theory.knee != null">, knee ~{{ theory.knee.toFixed(0) }}d</template
          ><template v-else>, no knee in range</template
          ><template v-if="theory.split"
            >; re-anchored at {{ PARAM_TABLE_MIN_DIGITS }}d (parameter table)</template
          >) · {{ repLabel }}</template
        ></span
      >
      <span
        v-if="showFit && fit"
        class="cursor-default"
        :title="
          'OLS fit of ln(time) = β₀ + α · √(ln N · ln ln N) on ' +
          fit.n +
          ' representative points · ' +
          repLabel
        "
        ><svg width="22" height="8">
          <line
            x1="0"
            x2="22"
            y1="4"
            y2="4"
            stroke="var(--color-accent)"
            stroke-width="2.8"
            stroke-dasharray="1.5 4"
            stroke-linecap="round"
          />
        </svg>
        Best fit: L<sub>N</sub>[½, {{ fit.alpha.toFixed(2) }}] (R² = {{ fit.r2.toFixed(3) }}, ≥{{
          fit.start
        }}d)</span
      >
    </div>

    <div
      v-if="source === 'warm' && sweep?.tiers"
      class="text-12 text-faint detail:block mt-8 hidden"
    >
      Tiers:
      {{ describeTiers(sweep.tiers) }}.<template v-if="sweep.tiers.some((t) => t.trim)">
        Trimmed buckets drop the single fastest and slowest vector (ranked by inner time) so
        smoothness outliers don't distort the curve.</template
      >
    </div>

    <div
      v-if="tip.show"
      class="rounded-control border-line bg-elev-2 text-12 shadow-pop pointer-events-none fixed z-50 max-w-280 border px-10 py-8"
      :style="tipStyle"
    >
      <div class="mb-2 font-[650]">{{ tip.title }}</div>
      <div v-for="r in tip.rows" :key="r" class="text-dim font-mono">{{ r }}</div>
    </div>
  </div>
</template>
