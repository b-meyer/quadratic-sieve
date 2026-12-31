<script setup lang="ts">
import { computed, ref } from 'vue';
import { PARAM_TABLE_MIN_DIGITS, linearScale, niceTicks, polyline } from '../../chart';

/**
 * One drawn line: polylines are split into `segments` (gaps, non-positive log values and the 50d
 * parameter-table break are never bridged).
 */
export interface LineSeries {
  key: string;
  label: string;
  color: string;
  dash?: string;
  segments: { digits: number; v: number; lo?: number; hi?: number }[][];
}

export interface FitOverlay {
  key: string;
  color?: string;
  curve: { digits: number; ms: number }[];
}

export interface HoverInfo {
  title: string;
  rows: string[];
}

const props = defineProps<{
  series: LineSeries[];
  scale: 'log' | 'linear' | 'symlog';
  fmtTick: (v: number) => string;
  yLabel: string;
  tipFor: (digits: number) => HoverInfo | null;
  /**
   * Horizontal reference values (e.g. 1.0 or 0), drawn as a dashed neutral rule.
   */
  refLines?: number[];
  /**
   * Shade lo..hi around each line.
   */
  bands?: boolean;
  /**
   * Draw a subtle dashed rule at the parameter-table break (50d).
   */
  showBreak?: boolean;
  /**
   * Empirical best-fit overlays (drawn dotted over a panel halo, no labels on lines).
   */
  fitOverlays?: FitOverlay[];
}>();

const W = 860,
  H = 340;
const M = { l: 68, r: 16, t: 14, b: 46 };
const plotW = W - M.l - M.r;
const plotH = H - M.t - M.b;
const SYM_LIN = 0.1;

const points = computed(() => props.series.flatMap((s) => s.segments.flat()));
const digitsAll = computed(() =>
  [...new Set(points.value.map((p) => p.digits))].sort((a, b) => a - b),
);
const xDomain = computed<[number, number]>(() => {
  const ds = digitsAll.value;
  if (!ds.length) return [0, 1];
  return ds[0] === ds[ds.length - 1] ? [ds[0] - 1, ds[0] + 1] : [ds[0], ds[ds.length - 1]];
});
const x = computed(() => linearScale(xDomain.value[0], xDomain.value[1], M.l, W - M.r));
const xTicks = computed(() => {
  const [lo, hi] = xDomain.value;
  const step = hi - lo > 40 ? 5 : 2;
  const out = [lo];
  for (let d = Math.ceil((lo + 1) / step) * step; d < hi; d += step) out.push(d);
  out.push(hi);
  return out;
});

function sym(v: number): number {
  return Math.sign(v) * Math.log10(1 + Math.abs(v) / SYM_LIN);
}

const extent = computed<[number, number]>(() => {
  let lo = Infinity,
    hi = -Infinity;
  for (const p of points.value) {
    const vs = props.bands && p.lo != null && p.hi != null ? [p.v, p.lo, p.hi] : [p.v];
    for (const v of vs) {
      if (!Number.isFinite(v) || (props.scale === 'log' && !(v > 0))) continue;
      lo = Math.min(lo, v);
      hi = Math.max(hi, v);
    }
  }
  for (const r of props.refLines ?? []) {
    if (props.scale === 'log' && !(r > 0)) continue;
    lo = Math.min(lo, r);
    hi = Math.max(hi, r);
  }
  if (!Number.isFinite(lo)) return props.scale === 'log' ? [0.5, 2] : [0, 1];
  return [lo, hi];
});

/**
 * Transformed axis range [t0, t1] and the forward transform.
 */
const axis = computed(() => {
  const [lo, hi] = extent.value;
  if (props.scale === 'log') {
    const l0 = Math.log10(lo),
      l1 = Math.log10(hi);
    const pad = Math.max((l1 - l0) * 0.08, 0.03);
    return { t: (v: number) => Math.log10(Math.max(v, 1e-12)), a: l0 - pad, b: l1 + pad };
  }
  if (props.scale === 'symlog') {
    const a = sym(Math.min(lo, 0)),
      b = sym(Math.max(hi, 0));
    const pad = Math.max((b - a) * 0.06, 0.05);
    return { t: sym, a: a - pad, b: b + pad };
  }
  const a = Math.min(0, lo);
  const b = hi > a ? hi + (hi - a) * 0.05 : a + 1;
  return { t: (v: number) => v, a, b };
});
const y = computed(() => {
  const { t, a, b } = axis.value;
  const f = linearScale(a, b, M.t + plotH, M.t);
  return (v: number) => f(t(v));
});

const yTicks = computed<number[]>(() => {
  const { a, b } = axis.value;
  if (props.scale === 'linear') return niceTicks(a, b, 5);
  if (props.scale === 'symlog') {
    const out = [0];
    for (let k = -1; k <= 9; k++) {
      const v = Math.pow(10, k);
      if (sym(v) <= b) out.push(v);
      if (sym(-v) >= a) out.push(-v);
    }
    return out.sort((p, q) => p - q);
  }
  const lo = Math.pow(10, a),
    hi = Math.pow(10, b);
  for (const mults of [[1], [1, 2, 5]]) {
    const out: number[] = [];
    for (let e = Math.floor(a) - 1; e <= Math.ceil(b); e++)
      for (const m of mults) {
        const v = m * Math.pow(10, e);
        if (v >= lo * 0.9999 && v <= hi * 1.0001) out.push(Number(v.toPrecision(6)));
      }
    if (out.length >= 3 || mults.length > 1) return out;
  }
  return [];
});

function line(seg: LineSeries['segments'][number]): string {
  return polyline(seg.map((p) => [x.value(p.digits), y.value(p.v)]));
}
function band(seg: LineSeries['segments'][number]): string {
  const s = seg.filter((p) => p.lo != null && p.hi != null);
  return polyline([
    ...s.map((p) => [x.value(p.digits), y.value(p.hi!)] as [number, number]),
    ...[...s].reverse().map((p) => [x.value(p.digits), y.value(p.lo!)] as [number, number]),
  ]);
}

const colW = computed(() => {
  const n = digitsAll.value.length;
  return n > 1 ? plotW / (n - 1) : plotW;
});
const dots = computed(() => props.series.length <= 8);

const tip = ref({ show: false, x: 0, y: 0, d: 0, title: '', rows: [] as string[] });
function onCol(e: MouseEvent, d: number) {
  const info = props.tipFor(d);
  if (!info) {
    tip.value.show = false;
    return;
  }
  const MAX = 16;
  const rows =
    info.rows.length > MAX
      ? [...info.rows.slice(0, MAX), `… +${info.rows.length - MAX} more`]
      : info.rows;
  tip.value = { show: true, x: e.clientX, y: e.clientY, d, title: info.title, rows };
}
</script>

<template>
  <div>
    <svg
      v-if="series.length && digitsAll.length"
      class="block h-auto w-full overflow-visible"
      :viewBox="`0 0 ${W} ${H}`"
      @mouseleave="tip.show = false"
    >
      <g class="stroke-grid stroke-1">
        <line v-for="t in yTicks" :key="'g' + t" :x1="M.l" :x2="W - M.r" :y1="y(t)" :y2="y(t)" />
      </g>
      <g class="fill-faint font-mono text-[10.5px]">
        <text v-for="t in yTicks" :key="'yt' + t" :x="M.l - 8" :y="y(t) + 3" text-anchor="end">
          {{ fmtTick(t) }}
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
          {{ yLabel }}
        </text>
      </g>
      <g class="stroke-line stroke-1">
        <line :x1="M.l" :x2="M.l" :y1="M.t" :y2="M.t + plotH" />
        <line :x1="M.l" :x2="W - M.r" :y1="M.t + plotH" :y2="M.t + plotH" />
      </g>
      <line
        v-if="
          showBreak &&
          xDomain[0] < PARAM_TABLE_MIN_DIGITS - 0.5 &&
          xDomain[1] >= PARAM_TABLE_MIN_DIGITS
        "
        :x1="x(PARAM_TABLE_MIN_DIGITS - 0.5)"
        :x2="x(PARAM_TABLE_MIN_DIGITS - 0.5)"
        :y1="M.t"
        :y2="M.t + plotH"
        class="stroke-faint"
        stroke-width="1"
        stroke-dasharray="2 4"
        opacity="0.6"
      />
      <line
        v-for="r in refLines ?? []"
        :key="'r' + r"
        :x1="M.l"
        :x2="W - M.r"
        :y1="y(r)"
        :y2="y(r)"
        class="stroke-dim"
        stroke-width="1.4"
        stroke-dasharray="6 4"
      />
      <line
        v-if="tip.show"
        :x1="x(tip.d)"
        :x2="x(tip.d)"
        :y1="M.t"
        :y2="M.t + plotH"
        class="stroke-line"
        stroke-width="1"
      />

      <template v-for="s in series" :key="s.key">
        <template v-for="(seg, i) in s.segments" :key="s.key + i">
          <polygon
            v-if="bands && seg.length > 1"
            :points="band(seg)"
            :fill="s.color"
            opacity="0.16"
          />
          <polyline
            v-if="seg.length > 1"
            :points="line(seg)"
            fill="none"
            :stroke="s.color"
            stroke-width="2.2"
            stroke-linejoin="round"
            :stroke-dasharray="s.dash"
          />
          <template v-if="dots || seg.length === 1">
            <circle
              v-for="p in seg"
              :key="s.key + p.digits"
              :cx="x(p.digits)"
              :cy="y(p.v)"
              r="2.6"
              :fill="s.color"
              stroke="var(--color-panel)"
              stroke-width="1"
            />
          </template>
        </template>
      </template>

      <g v-if="fitOverlays?.length" pointer-events="none">
        <template v-for="f in fitOverlays" :key="f.key">
          <polyline
            v-if="f.curve.length >= 2"
            :points="polyline(f.curve.map((p) => [x(p.digits), y(p.ms)]))"
            fill="none"
            stroke="var(--color-panel)"
            stroke-width="4.6"
            stroke-linecap="round"
            opacity="0.88"
          />
          <polyline
            v-if="f.curve.length >= 2"
            :points="polyline(f.curve.map((p) => [x(p.digits), y(p.ms)]))"
            fill="none"
            :stroke="f.color ?? 'var(--color-accent)'"
            stroke-width="2.4"
            stroke-dasharray="1.5 4"
            stroke-linecap="round"
          />
        </template>
      </g>

      <rect
        v-for="d in digitsAll"
        :key="'c' + d"
        :x="x(d) - colW / 2"
        :y="M.t"
        :width="colW"
        :height="plotH"
        fill="transparent"
        @mouseenter="onCol($event, d)"
        @mousemove="onCol($event, d)"
        @click="onCol($event, d)"
      />
    </svg>
    <div v-else class="text-13 text-faint p-24 text-center">
      No data recorded for this selection.
    </div>

    <div
      v-if="tip.show"
      class="rounded-control border-line bg-elev-2 text-12 shadow-pop pointer-events-none fixed z-50 max-w-320 border px-10 py-8"
      :style="{ left: tip.x + 14 + 'px', top: tip.y + 14 + 'px' }"
    >
      <div class="mb-2 font-[650]">{{ tip.title }}</div>
      <div v-for="r in tip.rows" :key="r" class="text-dim font-mono whitespace-pre">{{ r }}</div>
    </div>
  </div>
</template>
