<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue';
import { linearScale, logScale, logTicks, polyline } from '../../chart';
import type { MaxDoc, MaxLanguage, MaxSize } from '../../lib/maxData';
import { chainedReference, fmtMem, maxCounterMap } from '../../lib/maxData';
import { buildTheory, olsFit } from '../../lib/theory';
import { colorFor, langLabel } from '../../runtimes';
import { CI_LABEL } from '../../sweepData';
import { fmtAuto, fmtCi, fmtPct } from '../../units';
import TheoryLine from './TheoryLine.vue';

const props = defineProps<{
  doc: MaxDoc;
  langs: MaxLanguage[];
  kind: 'time' | 'memory';
  /**
   * Detailed mode: shows the Best fit toggle (time chart only); off by default.
   */
  detailed?: boolean;
}>();

const showFit = ref(Boolean(props.detailed));
watch(
  () => props.detailed,
  (det) => {
    showFit.value = Boolean(det);
  },
);

const root = ref<HTMLElement | null>(null);
const W = ref(860);
const H = 320;
const M = { l: 62, r: 18, t: 14, b: 44 };
let observer: ResizeObserver | null = null;

const plotW = computed(() => W.value - M.l - M.r);
const plotH = H - M.t - M.b;
const colors = computed<Record<string, string>>(() =>
  Object.fromEntries(
    props.langs.map((l) => [
      l.key,
      colorFor(
        props.langs.map((x) => x.target),
        l.target,
      ),
    ]),
  ),
);

const series = computed(() =>
  props.langs.map((l) => ({
    lang: l,
    points: l.sizes
      .filter(
        (s) =>
          s.passed &&
          s.digits >= props.doc.start_digits &&
          l.max_digits != null &&
          s.digits <= l.max_digits,
      )
      .flatMap((s) => {
        const v = props.kind === 'time' ? (s.elapsed_ms?.median ?? null) : s.peak_rss_mb;
        return v != null && Number.isFinite(v) ? [{ size: s, v }] : [];
      }),
    failure:
      l.sizes.find((s) => !s.passed && s.digits === l.first_fail_digits && s.peak_rss_mb != null) ??
      null,
  })),
);

const xDomain = computed(() => {
  const lo = props.doc.start_digits;
  let hi = lo;
  for (const s of series.value) {
    for (const p of s.points) hi = Math.max(hi, p.size.digits);
    if (s.lang.first_fail_digits != null) hi = Math.max(hi, s.lang.first_fail_digits);
  }
  return [lo, hi > lo ? hi : lo + 1] as const;
});
const x = computed(() =>
  linearScale(xDomain.value[0], xDomain.value[1], M.l + 4, W.value - M.r - 6),
);

const yLo = computed(() => {
  const vals = series.value.flatMap((s) => s.points.map((p) => p.v)).filter((v) => v > 0);
  return vals.length ? Math.min(...vals) / 1.8 : 1;
});
const yHi = computed(() => {
  const vals = series.value.flatMap((s) => s.points.map((p) => p.v));
  if (props.kind === 'time') vals.push(props.doc.timeout_s * 1000);
  else
    for (const s of series.value)
      if (s.failure?.peak_rss_mb != null) vals.push(s.failure.peak_rss_mb);
  return vals.length ? Math.max(...vals) * 1.6 : 10;
});
const y = computed(() => logScale(yLo.value, yHi.value, M.t + plotH, M.t));

/**
 * Reference series of the time chart: per-language series chained by the median step ratios of the
 * languages present at both sizes (see chainedReference), so slower languages ending at their
 * maximum do not make it dip.
 */
const reference = computed(() =>
  chainedReference(
    series.value.map((s) => s.points.map((p) => ({ digits: p.size.digits, v: p.v }))),
  ),
);

/**
 * Theoretical time curve, time chart only. Memory has no principled theory curve in this codebase
 * (L_N[1/2, 1] models sieve work, not peak RSS), so the memory chart stays bare. c is fitted on the
 * sieve-dominated tail of the reference series and the curve spans the whole Max digit range. Max
 * starts at or above the parameter-table break, so only that branch draws.
 */
const countersByDigit = computed(() => maxCounterMap(props.doc));

const theory = computed(() =>
  props.kind === 'time'
    ? buildTheory(reference.value, xDomain.value[0], xDomain.value[1], countersByDigit.value)
    : null,
);

/**
 * Best fit (Detailed only): OLS of ln(time) on sqrt(ln N * ln ln N) over the reference series,
 * drawn only over the fitted range.
 */
const fit = computed(() => (props.detailed && showFit.value ? olsFit(reference.value) : null));

const yTicks = computed(() => {
  const all = logTicks(yLo.value / 10, yHi.value * 10)
    .flatMap((d) => [d, d * 2, d * 5])
    .filter((t) => t >= yLo.value * 0.999 && t <= yHi.value * 1.001);
  const major = all.filter((t) => Math.abs(Math.log10(t) - Math.round(Math.log10(t))) < 1e-9);
  return all.length > 10 ? major : all;
});
const xTicks = computed(() => {
  const [lo, hi] = xDomain.value;
  const step = W.value < 650 ? 4 : 2;
  const ticks: number[] = [];
  for (let t = lo; t <= hi; t += step) ticks.push(t);
  return ticks;
});

function tick(v: number): string {
  if (props.kind === 'time') return fmtAuto(v);
  return v >= 1000 ? Number((v / 1000).toFixed(2)) + ' GB' : Number(v.toFixed(2)) + ' MB';
}

interface Tip {
  show: boolean;
  x: number;
  y: number;
  title: string;
  rows: string[];
}
const tip = ref<Tip>({ show: false, x: 0, y: 0, title: '', rows: [] });
const tipStyle = computed(() => {
  const flip = tip.value.x > window.innerWidth - 320;
  const above = tip.value.y > window.innerHeight - 220;
  return {
    left: Math.max(8, flip ? tip.value.x - 14 : tip.value.x + 14) + 'px',
    top: (above ? tip.value.y - 14 : tip.value.y + 14) + 'px',
    transform: (flip ? 'translateX(-100%) ' : '') + (above ? 'translateY(-100%)' : ''),
  };
});

function onPoint(e: MouseEvent, l: MaxLanguage, s: MaxSize) {
  tip.value = {
    show: true,
    x: e.clientX,
    y: e.clientY,
    title: langLabel(l.target) + ' · ' + s.digits + ' digits' + (s.passed ? '' : ' · failed'),
    rows: [
      s.elapsed_ms
        ? (s.passed ? 'median inner ' : 'median inner of solved vectors ') +
          fmtAuto(s.elapsed_ms.median) +
          ' (' +
          fmtAuto(s.elapsed_ms.min) +
          '–' +
          fmtAuto(s.elapsed_ms.max) +
          ')'
        : 'no inner time recorded',
      ...(s.elapsed_ms?.ci95_low != null && s.elapsed_ms.ci95_high != null
        ? [CI_LABEL + ' ' + fmtCi(s.elapsed_ms.ci95_low, s.elapsed_ms.ci95_high)]
        : []),
      ...(s.cpu_ms
        ? [
            'CPU time ' +
              fmtAuto(s.cpu_ms.median) +
              (s.cpu_util ? ' · utilisation ' + fmtPct(s.cpu_util.median) : ''),
          ]
        : []),
      'peak memory ' + fmtMem(s.peak_rss_mb),
      s.solved + '/' + s.total + ' solved',
      ...(!s.passed ? ['failure: ' + s.failures.join(', ')] : []),
      'runtime settings: ' + (l.runtime_args.length ? l.runtime_args.join(' ') : 'default'),
    ],
  };
}
function onFailure(e: MouseEvent, l: MaxLanguage) {
  const s = l.sizes.find((z) => z.digits === l.first_fail_digits);
  if (s) onPoint(e, l, s);
}
function onMove(e: MouseEvent) {
  if (tip.value.show) {
    tip.value.x = e.clientX;
    tip.value.y = e.clientY;
  }
}

onMounted(() => {
  if (!root.value) return;
  const update = () => {
    if (root.value && root.value.clientWidth > 0) W.value = Math.max(260, root.value.clientWidth);
  };
  update();
  observer = new ResizeObserver(update);
  observer.observe(root.value);
});
onUnmounted(() => observer?.disconnect());
</script>

<template>
  <div ref="root" class="min-w-0">
    <h3 class="text-16 mb-2">
      {{ kind === 'time' ? 'Time vs digits of N' : 'Peak memory vs digits of N' }}
    </h3>
    <div v-if="detailed" class="mb-8 flex flex-wrap items-center gap-8">
      <button
        class="btn"
        :class="{ 'btn-active': showFit }"
        title="Empirical best fit L_N[½, α]: OLS regression of ln(time) on √(ln N · ln ln N) over the Max range"
        @click="showFit = !showFit"
      >
        Best fit
      </button>
    </div>
    <p class="text-13 text-dim m-0 mb-10">
      {{
        kind === 'time'
          ? 'Median inner time per digit count · log scale'
          : 'Maximum peak RSS across the ' +
            doc.per_digit +
            ' test vectors at each digit count · log scale'
      }}
    </p>
    <svg
      class="block h-auto w-full overflow-visible"
      :viewBox="'0 0 ' + W + ' ' + H"
      role="img"
      :aria-label="kind === 'time' ? 'Median inner time by digits' : 'Peak memory by digits'"
      @mousemove="onMove"
      @mouseleave="tip.show = false"
    >
      <g class="*:stroke-grid *:stroke-1">
        <line v-for="t in yTicks" :key="'g' + t" :x1="M.l" :x2="W - M.r" :y1="y(t)" :y2="y(t)" />
      </g>
      <g class="fill-faint font-mono text-[10.5px]">
        <text v-for="t in yTicks" :key="'yt' + t" :x="M.l - 8" :y="y(t) + 3" text-anchor="end">
          {{ tick(t) }}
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
      <text
        class="fill-dim text-11 font-semibold"
        :x="M.l + plotW / 2"
        :y="H - 6"
        text-anchor="middle"
      >
        digits of N
      </text>
      <g class="*:stroke-line *:stroke-1">
        <line :x1="M.l" :x2="M.l" :y1="M.t" :y2="M.t + plotH" />
        <line :x1="M.l" :x2="W - M.r" :y1="M.t + plotH" :y2="M.t + plotH" />
      </g>
      <g v-if="kind === 'time'">
        <line
          class="stroke-dim"
          :x1="M.l"
          :x2="W - M.r"
          :y1="y(doc.timeout_s * 1000)"
          :y2="y(doc.timeout_s * 1000)"
          stroke-dasharray="6 4"
        />
        <text
          class="fill-dim text-11"
          :x="M.l + 8"
          :y="y(doc.timeout_s * 1000) - 6"
          text-anchor="start"
        >
          {{ doc.timeout_s }} s limit
        </text>
      </g>
      <defs v-if="theory">
        <clipPath :id="'max-plot-clip-' + kind">
          <rect :x="M.l" :y="M.t" :width="plotW" :height="plotH" />
        </clipPath>
      </defs>
      <g v-for="s in series" :key="s.lang.key">
        <polyline
          :points="polyline(s.points.map((p) => [x(p.size.digits), y(Math.max(p.v, yLo))]))"
          fill="none"
          :stroke="colors[s.lang.key]"
          stroke-width="2.2"
          stroke-linejoin="round"
        />
        <line
          v-if="kind === 'time' && s.lang.first_fail_digits != null && s.points.length"
          :x1="x(s.points[s.points.length - 1].size.digits)"
          :y1="y(Math.max(s.points[s.points.length - 1].v, yLo))"
          :x2="x(s.lang.first_fail_digits)"
          :y2="y(doc.timeout_s * 1000)"
          :stroke="colors[s.lang.key]"
          stroke-width="1.5"
          stroke-dasharray="3 3"
        />
        <g v-if="kind === 'time' && s.lang.first_fail_digits != null" class="text-[15px] font-bold">
          <text
            :x="x(s.lang.first_fail_digits)"
            :y="y(doc.timeout_s * 1000) + 5"
            text-anchor="middle"
            :style="{ fill: colors[s.lang.key] }"
            @mousemove="onFailure($event, s.lang)"
          >
            ✕
          </text>
        </g>
        <template v-if="kind === 'memory' && s.failure && s.failure.peak_rss_mb != null">
          <line
            v-if="s.points.length"
            :x1="x(s.points[s.points.length - 1].size.digits)"
            :y1="y(Math.max(s.points[s.points.length - 1].v, yLo))"
            :x2="x(s.failure.digits)"
            :y2="y(Math.max(s.failure.peak_rss_mb, yLo))"
            :stroke="colors[s.lang.key]"
            stroke-width="1.5"
            stroke-dasharray="3 3"
          />
        </template>
        <g
          v-for="p in s.points"
          :key="p.size.digits"
          @mousemove="onPoint($event, s.lang, p.size)"
          @click="onPoint($event, s.lang, p.size)"
        >
          <circle
            :cx="x(p.size.digits)"
            :cy="y(Math.max(p.v, yLo))"
            :r="p.size.digits === s.lang.max_digits ? 4.5 : 3.2"
            :fill="colors[s.lang.key]"
            class="stroke-panel"
            stroke-width="1.2"
          />
          <circle :cx="x(p.size.digits)" :cy="y(Math.max(p.v, yLo))" r="7" fill="transparent" />
        </g>
        <text
          v-if="kind === 'memory' && s.failure && s.failure.peak_rss_mb != null"
          class="text-[15px] font-bold"
          :x="x(s.failure.digits)"
          :y="y(Math.max(s.failure.peak_rss_mb, yLo)) + 5"
          text-anchor="middle"
          :style="{ fill: colors[s.lang.key] }"
          @mousemove="onPoint($event, s.lang, s.failure)"
          @click="onPoint($event, s.lang, s.failure)"
        >
          ✕
        </text>
      </g>
      <g v-if="theory || fit" pointer-events="none" :clip-path="'url(#max-plot-clip-' + kind + ')'">
        <TheoryLine v-if="theory" :points="theory.curve.map((p) => [x(p.digits), y(p.ms)])" />
        <template v-if="fit">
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

    <div
      v-if="(detailed && theory) || fit"
      class="text-12 text-dim mt-8 flex flex-wrap items-center gap-14 select-none"
    >
      <span v-if="detailed && theory" class="inline-flex items-center gap-6">
        <svg width="22" height="8">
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
        Theory: Spec v5 cost model T(N) = c · W(N) (R² = {{ theory.r2.toFixed(3) }},
        {{ theory.n }} sizes)
      </span>
      <span v-if="fit" class="inline-flex items-center gap-6">
        <svg width="22" height="8">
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
        Best fit {{ fit.from }}–{{ fit.to }}d: L<sub>N</sub>[½, {{ fit.alpha.toFixed(2) }}] (R² =
        {{ fit.r2.toFixed(3) }}, {{ fit.n }} pts)
      </span>
    </div>

    <div
      v-if="tip.show"
      class="rounded-control border-line bg-elev-2 text-12 shadow-pop pointer-events-none fixed z-50 w-max max-w-[min(300px,calc(100vw-16px))] border px-10 py-8 wrap-anywhere"
      :style="tipStyle"
      role="tooltip"
    >
      <div class="mb-2 font-[650]">{{ tip.title }}</div>
      <div class="text-dim font-mono">
        <div v-for="r in tip.rows" :key="r">{{ r }}</div>
      </div>
    </div>
  </div>
</template>
