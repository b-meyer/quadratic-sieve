<script setup lang="ts">
import { computed, ref } from "vue";
import type { Run, SweepDoc } from "../../metrics";
import { fmtMs, langColors } from "../../metrics";
import type { Metric, Source } from "../../sweepData";
import { activeLangs, bucketize, describeTiers, geomean, lnShape, samplesFor } from "../../sweepData";
import { linearScale, logScale, logTicks, niceTicks, polyline } from "../../chart";
import { langLabel } from "../../runtimes";
import { fmtTimeTick, timeUnit } from "../../units";

const props = defineProps<{ run: Run | null; sweep: SweepDoc | null; langs: string[]; source: Source; metric: Metric }>();

const W = 860, H = 380;
const M = { l: 58, r: 16, t: 14, b: 46 };
const plotW = W - M.l - M.r;
const plotH = H - M.t - M.b;

const yMode = ref<"log" | "linear">("log");
const showBand = ref(false);
const showRef = ref(true);
const colors = computed(() => langColors(props.langs));

const data = computed(() => samplesFor(props.source, props.langs, props.run, props.sweep));
const shown = computed(() => activeLangs(props.langs, data.value));
const tiers = computed(() => (props.source === "warm" ? props.sweep?.tiers : undefined));
const series = computed(() => Object.fromEntries(shown.value.map((l) => [l, bucketize(data.value[l], props.metric, tiers.value)])));

// Warm sweep: the digit bucket where a language first exceeded the per-vector timeout (null for cold / no cutoff).
const timeoutS = computed(() => props.sweep?.timeout_s ?? 20);
const cutoffs = computed(() =>
  props.source !== "warm"
    ? []
    : shown.value.flatMap((l) => {
        const d = props.sweep?.languages[l]?.cutoff_digits;
        return d != null ? [{ lang: l, digits: d, solved: series.value[l].find((b) => b.digits === d)?.raw ?? 0 }] : [];
      }),
);

const digitsDomain = computed(() => {
  let lo = Infinity, hi = 0;
  for (const l of shown.value) for (const b of series.value[l]) { lo = Math.min(lo, b.digits); hi = Math.max(hi, b.digits); }
  for (const c of cutoffs.value) hi = Math.max(hi, c.digits);
  if (!Number.isFinite(lo)) return [0, 1] as const;
  return lo === hi ? ([lo - 1, hi + 1] as const) : ([lo, hi] as const);
});
const range = computed(() => {
  let lo = Infinity, hi = 0;
  for (const l of shown.value) for (const b of series.value[l]) { lo = Math.min(lo, b.min); hi = Math.max(hi, b.max); }
  if (cutoffs.value.length) hi = Math.max(hi, timeoutS.value * 1000);
  return Number.isFinite(lo) ? { lo, hi } : { lo: 0.001, hi: 1 };
});

// L_N[1/2,1] shape, anchored on the fastest language's geometric mean so only the *slope* is compared.
const refCurve = computed(() => {
  if (!shown.value.length) return null;
  const gm = shown.value.map((l) => ({ l, gm: geomean(series.value[l].map((b) => b.med)) })).sort((a, b) => a.gm - b.gm)[0];
  const pts = series.value[gm.l];
  const c = geomean(pts.map((b) => b.med / lnShape(b.digits)));
  const lo = digitsDomain.value[0], hi = digitsDomain.value[1];
  const ds = Array.from({ length: hi - lo + 1 }, (_, i) => lo + i);
  return { anchor: gm.l, pts: ds.map((d) => ({ digits: d, ms: c * lnShape(d) })) };
});

const x = computed(() => linearScale(digitsDomain.value[0], digitsDomain.value[1], M.l, W - M.r));
const yLo = computed(() => (yMode.value === "log" ? Math.max(range.value.lo / 1.8, 1e-4) : 0));
const yHi = computed(() => range.value.hi * (yMode.value === "log" ? 1.6 : 1.05));
const y = computed(() => (yMode.value === "log" ? logScale(yLo.value, yHi.value, M.t + plotH, M.t) : linearScale(0, yHi.value, M.t + plotH, M.t)));
// Log axis: 1-2-5 ticks per decade (keeps a narrow range, like the cold wall times, readable).
const yTicks = computed(() => {
  if (yMode.value !== "log") return niceTicks(0, yHi.value, 5);
  const decades = logTicks(yLo.value / 10, yHi.value * 10);
  const all = decades.flatMap((d) => [d, d * 2, d * 5]).filter((t) => t >= yLo.value * 0.999 && t <= yHi.value * 1.001);
  const major = all.filter((t) => Math.abs(Math.log10(t) - Math.round(Math.log10(t))) < 1e-9);
  return all.length > 14 ? major : all;
});
const xTicks = computed(() => {
  const [lo, hi] = digitsDomain.value;
  // Quick bench: tick exactly the sparse anchor digits (every-other-digit ticks would miss odd anchors such as 39d).
  const anchors = props.source === "warm" ? props.sweep?.anchor_digits?.filter((d) => d >= lo && d <= hi) : undefined;
  if (anchors?.length) return anchors;
  return Array.from({ length: hi - lo + 1 }, (_, i) => lo + i).filter((d) => d === lo || d === hi || d % 2 === 0);
});

function line(l: string): string {
  return polyline(series.value[l].map((b) => [x.value(b.digits), y.value(Math.max(b.med, yLo.value))]));
}
function band(l: string): string {
  const s = series.value[l];
  const top = s.map((b) => [x.value(b.digits), y.value(Math.max(b.max, yLo.value))] as [number, number]);
  const bot = [...s].reverse().map((b) => [x.value(b.digits), y.value(Math.max(b.min, yLo.value))] as [number, number]);
  return polyline([...top, ...bot]);
}

interface Tip { show: boolean; x: number; y: number; title: string; rows: string[] }
const tip = ref<Tip>({ show: false, x: 0, y: 0, title: "", rows: [] });
function onEnter(e: MouseEvent, l: string, b: { digits: number; med: number; mean: number; min: number; max: number; count: number; raw: number }) {
  const runs = b.raw === b.count ? `${b.raw} run${b.raw > 1 ? "s" : ""}` : `${b.raw} runs (trimmed ${b.count})`;
  const total = props.sweep?.languages[l]?.vectors.filter((v) => v.digits === b.digits && v.status !== "skipped").length;
  const partial = props.source === "warm" && total != null && b.raw < total ? ` · only ${b.raw} of ${total} finished in ${timeoutS.value} s` : "";
  tip.value = { show: true, x: e.clientX, y: e.clientY, title: `${langLabel(l)} · ${b.digits} digits`, rows: [`median ${fmtMs(b.med)} · mean ${fmtMs(b.mean)}`, `min ${fmtMs(b.min)} · max ${fmtMs(b.max)}${b.min > 0 ? ` (${(b.max / b.min).toFixed(1)}× spread)` : ""}`, runs + partial] };
}
function onCutoff(e: MouseEvent, c: { lang: string; digits: number; solved: number }) {
  tip.value = { show: true, x: e.clientX, y: e.clientY, title: `${langLabel(c.lang)} · ${c.digits} digits`, rows: [`exceeded the ${timeoutS.value} s per-vector timeout`, c.solved ? `${c.solved} vector${c.solved > 1 ? "s" : ""} in this bucket still finished` : "no vector in this bucket finished", "higher digit counts were skipped"] };
}
// Keep the tooltip on screen at the wide top end: flip it to the left of the cursor near the right edge.
const tipStyle = computed(() => {
  const flip = tip.value.x > window.innerWidth - 300;
  return { left: tip.value.x + (flip ? -14 : 14) + "px", top: tip.value.y + 14 + "px", transform: flip ? "translateX(-100%)" : "none" };
});
function onMove(e: MouseEvent) { tip.value.x = e.clientX; tip.value.y = e.clientY; }
const ylabel = computed(() => (props.metric === "inner" ? `inner ${timeUnit.value} (in-process)` : props.source === "warm" ? `wall ${timeUnit.value} (round trip)` : `wall ${timeUnit.value} (process)`));
</script>

<template>
  <div class="card">
    <div class="row" style="margin-bottom: 10px">
      <div>
        <div class="card-title">Scaling: time vs digits of N</div>
        <div class="card-sub" style="margin: 0">
          Median per digit count, shaded min–max · {{ source === "warm" ? "warm batch sweep" : "cold conformance run (fresh process per vector)" }} · {{ metric }} time
        </div>
        <div v-if="source === 'warm' && sweep?.tiers" class="card-sub" style="margin: 2px 0 0">{{ sweep.anchor_digits?.length ? "Quick bench anchors" : "Tiers" }}: {{ describeTiers(sweep.tiers) }}.<template v-if="sweep.tiers.some((t) => t.trim)"> Trimmed buckets drop the single fastest and slowest vector (ranked by inner time) so smoothness outliers don't distort the curve.</template></div>
      </div>
      <div class="spacer"></div>
      <div class="controls">
        <div class="control-group">
          <button :class="{ active: yMode === 'log' }" @click="yMode = 'log'">Log</button>
          <button :class="{ active: yMode === 'linear' }" @click="yMode = 'linear'">Linear</button>
        </div>
        <button :class="{ active: showBand }" @click="showBand = !showBand">Min–max band</button>
        <button :class="{ active: showRef }" title="exp(√(ln N · ln ln N)), anchored to the fastest language" @click="showRef = !showRef">L<sub>N</sub>[½, 1] shape</button>
      </div>
    </div>

    <svg v-if="shown.length" class="chart-svg" :viewBox="`0 0 ${W} ${H}`" @mousemove="onMove" @mouseleave="tip.show = false">
      <line v-for="t in yTicks" :key="'g' + t" class="grid-line" :x1="M.l" :x2="W - M.r" :y1="y(t)" :y2="y(t)" />
      <text v-for="t in yTicks" :key="'yt' + t" class="axis-text" :x="M.l - 8" :y="y(t) + 3" text-anchor="end">{{ fmtTimeTick(t) }}</text>
      <text v-for="t in xTicks" :key="'xt' + t" class="axis-text" :x="x(t)" :y="M.t + plotH + 16" text-anchor="middle">{{ t }}</text>
      <text class="axis-title" :x="M.l + plotW / 2" :y="H - 6" text-anchor="middle">digits of N</text>
      <text class="axis-title" :x="-(M.t + plotH / 2)" :y="13" transform="rotate(-90)" text-anchor="middle">{{ ylabel }}</text>
      <line class="axis-line" :x1="M.l" :x2="M.l" :y1="M.t" :y2="M.t + plotH" />
      <line class="axis-line" :x1="M.l" :x2="W - M.r" :y1="M.t + plotH" :y2="M.t + plotH" />

      <polyline v-if="showRef && refCurve" :points="polyline(refCurve.pts.map((p) => [x(p.digits), y(Math.max(p.ms, yLo))]))" fill="none" stroke="var(--text-faint)" stroke-width="1.6" stroke-dasharray="5 4" />
      <g v-for="c in cutoffs" :key="'co' + c.lang">
        <line :x1="x(c.digits)" :x2="x(c.digits)" :y1="M.t" :y2="M.t + plotH" :stroke="colors[c.lang]" stroke-width="1" stroke-dasharray="2 4" opacity="0.7" />
        <text :x="x(c.digits)" :y="y(timeoutS * 1000) + 5" text-anchor="middle" :style="{ fill: colors[c.lang], fontSize: '15px', fontWeight: 700, cursor: 'help' }" @mouseenter="onCutoff($event, c)">✕</text>
      </g>
      <template v-for="l in shown" :key="l">
        <polygon v-if="showBand" :points="band(l)" :fill="colors[l]" opacity="0.16" />
        <polyline :points="line(l)" fill="none" :stroke="colors[l]" stroke-width="2.2" stroke-linejoin="round" />
        <circle v-for="b in series[l]" :key="l + b.digits" :cx="x(b.digits)" :cy="y(Math.max(b.med, yLo))" r="3.2" :fill="colors[l]" stroke="var(--panel)" stroke-width="1.2" @mouseenter="onEnter($event, l, b)" />
      </template>
    </svg>
    <div v-else class="empty">No {{ source }} timings recorded{{ source === "warm" ? " — run python3 core/sweep.py --record" : "" }}.</div>

    <div class="legend">
      <span v-for="l in shown" :key="l" class="legend-item"><span class="dot" :style="{ background: colors[l] }"></span> {{ langLabel(l) }}</span>
      <span v-for="c in cutoffs" :key="'lg' + c.lang" class="legend-item" style="cursor: default"><b :style="{ color: colors[c.lang] }">✕</b> {{ langLabel(c.lang) }} ceiling: {{ sweep?.languages[c.lang]?.max_digits_solved ?? "?" }}d, timed out at {{ c.digits }}d</span>
      <span v-if="showRef && refCurve" class="legend-item"><svg width="22" height="8"><line x1="0" x2="22" y1="4" y2="4" stroke="var(--text-faint)" stroke-width="1.6" stroke-dasharray="5 4" /></svg> L<sub>N</sub>[½,1] shape · anchored to {{ langLabel(refCurve.anchor) }}</span>
    </div>

    <div v-if="tip.show" class="tooltip" :style="tipStyle">
      <div class="t-title">{{ tip.title }}</div>
      <div v-for="r in tip.rows" :key="r" class="t-row">{{ r }}</div>
    </div>
  </div>
</template>
