<script setup lang="ts">
import { computed } from "vue";
import { SPEC_ALPHA, SPEC_SCALE, lnOfDecimal, scaleFromDigits, scaleFromLn, specKnobs, type ScalingKnobs } from "../../lib/scaling";
import type { Trace } from "../../lib/trace";

/**
 * Formula-only explorer: how B(N), |FB| and M(N) scale with the size of N, and what that does to the matrix.
 * No factoring happens here; the "observed" table comes from the real runs recorded in metrics/traces.json.
 */
const props = defineProps<{ traces: Trace[] }>();
const digits = defineModel<number>("digits", { required: true });
const knobs = defineModel<ScalingKnobs>("knobs", { required: true });

function set<K extends keyof ScalingKnobs>(k: K, v: ScalingKnobs[K]) {
  knobs.value = { ...knobs.value, [k]: v };
}
const num = (e: Event) => Number((e.target as HTMLInputElement).value);
const spec = computed(() => knobs.value.formula === "spec");

const cur = computed(() => scaleFromDigits(digits.value, knobs.value));
const ref1 = computed(() => scaleFromDigits(digits.value, specKnobs()));
const cells = computed(() => cur.value.M * cur.value.fb);
const refCells = computed(() => ref1.value.M * ref1.value.B);

/* silhouette (to scale, shared scale for both rectangles) */
const SW = 300, SH = 190;
const sil = computed(() => {
  const w = Math.max(ref1.value.B, cur.value.fb), h = Math.max(ref1.value.M, cur.value.M);
  const s = Math.min((SW - 8) / w, (SH - 8) / h);
  return { s, rw: ref1.value.B * s, rh: ref1.value.M * s, cw: cur.value.fb * s, ch: cur.value.M * s };
});

/* B(N) & M(N) curves vs digits */
const W = 420, H = 190, mL = 38, mR = 12, mT = 12, mB = 30;
const ds = Array.from({ length: 39 }, (_, i) => i + 2);
const X = (d: number) => mL + ((d - 2) / 38) * (W - mL - mR);
const Y = (v: number) => mT + (1 - Math.log10(Math.max(1, v)) / Math.log10(5000)) * (H - mT - mB);
const line = (f: (d: number) => number) => ds.map((d, i) => (i ? "L" : "M") + X(d).toFixed(1) + " " + Y(f(d)).toFixed(1)).join(" ");
const specB = computed(() => line((d) => scaleFromDigits(d, specKnobs()).B));
const curB = computed(() => line((d) => scaleFromDigits(d, knobs.value).fb));
const curM = computed(() => line((d) => scaleFromDigits(d, knobs.value).M));
const ticks = [1, 10, 100, 1000];

const observed = computed(() =>
  props.traces.map((t) => {
    const mine = scaleFromLn(lnOfDecimal(t.n), knobs.value);
    return { t, mine };
  }),
);
const maxScan = computed(() => Math.max(1, ...props.traces.map((t) => t.sieve.scanned)));
const bar = (n: number) => Math.max(2, (Math.log10(n) / Math.log10(maxScan.value)) * 100);
</script>

<template>
  <section class="card" id="scaling">
    <div class="eyebrow">Scaling explorer · formulas only</div>
    <h2 style="font-size: 18px; margin: 2px 0 4px">How B and M grow with the size of N</h2>
    <p class="card-sub" style="max-width: 880px; margin-bottom: 14px">
      Neither number is chosen by hand: stage 1 derives B (factor-base columns) from N, and M (matrix rows) follows from B. Turn the knobs on those scaling functions to see how the
      matrix silhouette changes. Nothing is solved here — the "observed" numbers further down come from the real Python runs in <code>metrics/traces.json</code>.
    </p>

    <div class="grid3">
      <div class="knobs">
        <div class="kb">
          <div class="label">Input size · digits of N <b class="mono" style="color: var(--text)">{{ digits }}</b></div>
          <input type="range" min="3" max="40" step="1" :value="digits" @input="digits = num($event)" style="width: 100%" />
          <div class="chips">
            <button v-for="t in traces" :key="t.id" :class="{ active: digits === t.digits }" @click="digits = t.digits" :title="'digits of ' + t.n">{{ t.digits }}d · {{ t.n }}</button>
          </div>
        </div>
        <div class="kb">
          <div class="label">Scaling function B(N)</div>
          <div class="control-group">
            <button :class="{ active: spec }" @click="set('formula', 'spec')">Spec v1</button>
            <button :class="{ active: !spec }" @click="set('formula', 'asymptotic')">Asymptotic L(N)<sup>α</sup></button>
          </div>
        </div>
        <div class="sliders" :class="{ locked: spec }">
          <label><span>exponent α <b class="mono">{{ (spec ? SPEC_ALPHA : knobs.alpha).toFixed(3) }}</b></span>
            <input type="range" min="0.15" max="0.7" step="0.005" :value="knobs.alpha" :disabled="spec" @input="set('alpha', num($event))" /></label>
          <label><span>scale c <b class="mono">{{ (spec ? SPEC_SCALE : knobs.scale).toFixed(2) }}</b></span>
            <input type="range" min="0.5" max="3" step="0.05" :value="knobs.scale" :disabled="spec" @input="set('scale', num($event))" /></label>
          <label><span>relation margin k <b class="mono">{{ (spec ? 1 : knobs.margin).toFixed(2) }}</b></span>
            <input type="range" min="1" max="2" step="0.05" :value="knobs.margin" :disabled="spec" @input="set('margin', num($event))" /></label>
          <div class="hint" v-if="spec">Spec v1 is fixed: α = √2/4, c = 1.25, M = B + 1. Switch to Asymptotic to turn the knobs.</div>
          <button v-else class="reset" @click="knobs = { ...specKnobs(), qr: knobs.qr }">↺ back to spec values</button>
        </div>
        <div class="kb">
          <div class="label">Factor-base filter</div>
          <div class="control-group">
            <button :class="{ active: !knobs.qr }" @click="set('qr', false)">Spec v1 · all primes</button>
            <button :class="{ active: knobs.qr }" @click="set('qr', true)">v2 preview · (N/p) ≠ −1</button>
          </div>
          <div class="hint">Primes with Legendre symbol −1 cannot divide x² − N, so they are wasted columns — about half of them.</div>
        </div>
      </div>

      <div class="mid">
        <div class="formulas">
          <div class="label">Live scaling · {{ digits }}-digit N</div>
          <div class="f-line"><span class="f-k">ln N</span> ≈ {{ cur.lnN.toFixed(2) }}, <span class="f-k">ln ln N</span> = {{ cur.lnlnN.toFixed(3) }}</div>
          <div class="f-line"><span class="f-k">L(N)</span> = e<sup>√(ln N · ln ln N)</sup> ≈ <b>{{ cur.L.toExponential(2) }}</b></div>
          <div class="f-line"><span class="f-k">B</span> = trunc({{ cur.scale.toFixed(2) }} · L<sup>{{ cur.alpha.toFixed(3) }}</sup>) = <b class="big">{{ cur.B.toLocaleString() }}</b> primes</div>
          <div class="f-line"><span class="f-k">|FB|</span> = {{ knobs.qr ? "≈ 1 + (B−1)/2 after the QR filter" : "B (first B primes)" }} = <b class="big">{{ cur.fb.toLocaleString() }}</b> columns</div>
          <div class="f-line"><span class="f-k">M</span> = {{ spec ? "|FB| + 1" : "⌈" + knobs.margin.toFixed(2) + " · |FB|⌉ + 1" }} = <b class="big">{{ cur.M.toLocaleString() }}</b> rows</div>
        </div>
        <div class="sil">
          <div class="label">Matrix silhouette · rows × columns, to scale</div>
          <svg :width="SW" :height="SH" role="img" aria-label="matrix silhouette">
            <rect x="4" y="4" :width="sil.rw" :height="sil.rh" fill="var(--fail-bg)" stroke="var(--fail)" stroke-dasharray="4 3" />
            <rect x="4" y="4" :width="sil.cw" :height="sil.ch" fill="var(--accent-soft)" stroke="var(--accent)" stroke-width="1.5" />
          </svg>
          <div class="dim">
            <span class="chip accent">{{ cur.M.toLocaleString() }} × {{ cur.fb.toLocaleString() }} = {{ cells.toLocaleString() }} cells</span>
            <span class="chip cut">spec v1: {{ ref1.M.toLocaleString() }} × {{ ref1.B.toLocaleString() }} = {{ refCells.toLocaleString() }}</span>
            <span class="chip" :class="cells <= refCells ? 'pass' : 'warn'">{{ (cells / refCells).toFixed(2) }}× spec</span>
          </div>
        </div>
      </div>

      <div class="chart-box">
        <div class="label">B, |FB| and M against digits of N (log scale)</div>
        <svg :viewBox="'0 0 ' + W + ' ' + H" class="chart-svg" role="img" aria-label="scaling curves">
          <g v-for="t in ticks" :key="t">
            <line class="grid-line" :x1="mL" :x2="W - mR" :y1="Y(t)" :y2="Y(t)" />
            <text class="axis-text" :x="mL - 5" :y="Y(t) + 3" text-anchor="end">{{ t }}</text>
          </g>
          <text v-for="d in [4, 10, 16, 22, 28, 34, 40]" :key="d" class="axis-text" :x="X(d)" :y="H - 15" text-anchor="middle">{{ d }}</text>
          <text class="axis-title" :x="(mL + W - mR) / 2" :y="H - 2" text-anchor="middle">digits of N</text>
          <path :d="specB" fill="none" stroke="var(--text-faint)" stroke-width="1.5" stroke-dasharray="4 3" />
          <path :d="curM" fill="none" stroke="var(--c3)" stroke-width="1.5" />
          <path :d="curB" fill="none" stroke="var(--accent)" stroke-width="2" />
          <line :x1="X(digits)" :x2="X(digits)" :y1="mT" :y2="H - mB" stroke="var(--accent)" stroke-opacity=".4" />
          <circle :cx="X(digits)" :cy="Y(cur.fb)" r="4.5" fill="var(--accent)" />
          <circle :cx="X(digits)" :cy="Y(cur.M)" r="4" fill="var(--c3)" />
          <g v-for="t in traces" :key="t.id">
            <path :d="'M' + X(t.digits) + ' ' + (Y(t.B) - 6) + ' l5 6 l-5 6 l-5 -6 z'" fill="var(--pass)" />
          </g>
        </svg>
        <div class="legend">
          <span class="legend-item" style="cursor: default"><i class="dot" style="background: var(--text-faint)"></i>spec B</span>
          <span class="legend-item" style="cursor: default"><i class="dot" style="background: var(--accent)"></i>|FB| (your knobs)</span>
          <span class="legend-item" style="cursor: default"><i class="dot" style="background: var(--c3)"></i>M (your knobs)</span>
          <span class="legend-item" style="cursor: default"><i class="dot" style="background: var(--pass)"></i>B in a real trace</span>
        </div>
      </div>
    </div>

    <div class="label" style="margin: 18px 0 6px">What the real runs looked like · and what your knobs would choose</div>
    <div class="table-wrap" style="max-height: none">
      <table>
        <thead>
          <tr>
            <th>N</th><th class="num">digits</th><th class="num">B</th><th class="num">M</th><th>x scanned (log scale)</th><th class="num">hit rate</th>
            <th class="num">unused cols</th><th class="num">(N/p)=−1 cols</th><th class="num">QR-compatible rows</th><th>your knobs → |FB| × M</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="o in observed" :key="o.t.id" :class="{ cur: o.t.digits === digits }">
            <td class="mono">{{ o.t.n }}</td>
            <td class="num">{{ o.t.digits }}</td>
            <td class="num">{{ o.t.B }}</td>
            <td class="num">{{ o.t.M }}</td>
            <td style="min-width: 190px">
              <div class="sbar"><i :style="{ width: bar(o.t.sieve.scanned) + '%' }"></i></div>
              <span class="mono dim">{{ o.t.sieve.scanned.toLocaleString() }}</span>
            </td>
            <td class="num">1 in {{ Math.round(1 / o.t.sieve.hit_rate).toLocaleString() }}</td>
            <td class="num">{{ o.t.sieve.unused_columns }} / {{ o.t.B }}</td>
            <td class="num">{{ o.t.sieve.non_qr_columns }} / {{ o.t.B }}</td>
            <td class="num">{{ o.t.sieve.qr_compatible_relations }} / {{ o.t.sieve.relations_found }}</td>
            <td class="mono">{{ o.mine.fb }} × {{ o.mine.M }} <span class="dim">({{ ((o.mine.fb * o.mine.M) / (o.t.B * o.t.M)).toFixed(2) }}×)</span></td>
          </tr>
        </tbody>
      </table>
    </div>
    <ul class="guide">
      <li><b>Window grows fast.</b> The x-window needed is roughly M ÷ hit-rate; the hit-rate falls as N grows, so larger B (more primes ⇒ more smooth values) trades a bigger matrix for a shorter window.</li>
      <li><b>Wasted columns.</b> Roughly half the columns have (N/p) = −1. They are only used by relations with x² ≥ 2N (m &gt; 1) — in the larger traces nearly every relation is QR-compatible, so the filter would halve the matrix at no cost.</li>
      <li><b>Margin k.</b> Spec v1 collects exactly M = |FB| + 1 rows (nullity ≥ 1). Some dependencies are trivial (X ≡ ±Y), so extra rows give more nullity and more chances per run.</li>
    </ul>
  </section>
</template>

<style scoped>
.grid3 { display: grid; grid-template-columns: minmax(260px, 1fr) minmax(300px, 1.1fr) minmax(320px, 1.2fr); gap: 20px; }
@media (max-width: 1150px) { .grid3 { grid-template-columns: 1fr; } }
.knobs, .mid { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
.kb .label { margin-bottom: 6px; }
.chips { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 8px; }
.chips button { font-size: 11px; padding: 3px 8px; font-family: var(--font-mono); }
.sliders { display: flex; flex-direction: column; gap: 8px; padding: 10px 12px; border: 1px solid var(--border-soft); border-radius: 10px; background: var(--bg-elev); }
.sliders.locked { opacity: .6; }
.sliders label { display: flex; flex-direction: column; gap: 2px; font-size: 12px; color: var(--text-dim); }
.sliders label span { display: flex; justify-content: space-between; }
.sliders b { color: var(--text); }
.hint { font-size: 11.5px; color: var(--text-faint); margin-top: 6px; }
.sliders .hint { margin-top: 0; }
.reset { align-self: flex-start; font-size: 12px; padding: 3px 9px; }
.formulas { background: var(--bg-elev); border: 1px solid var(--border-soft); border-radius: 10px; padding: 12px 14px; display: flex; flex-direction: column; gap: 7px; }
.f-line { font-family: var(--font-mono); font-size: 12.5px; color: var(--text-dim); display: flex; flex-wrap: wrap; gap: 4px; align-items: baseline; }
.f-k { color: var(--accent); font-weight: 700; }
.f-line b { color: var(--text); }
.big { font-size: 16px; }
.sil { background: var(--bg-elev); border: 1px solid var(--border-soft); border-radius: 10px; padding: 12px 14px; }
.sil svg { display: block; margin: 8px 0; }
.sil .dim { display: flex; gap: 6px; flex-wrap: wrap; }
.dim { color: var(--text-faint); font-size: 12px; }
.chart-box { min-width: 0; }
.sbar { height: 6px; border-radius: 3px; background: var(--bg-elev-2); margin-bottom: 3px; }
.sbar i { display: block; height: 100%; border-radius: 3px; background: var(--accent); }
tr.cur { background: var(--accent-soft); }
.guide { margin: 14px 0 0; padding-left: 18px; color: var(--text-dim); font-size: 12.5px; display: flex; flex-direction: column; gap: 6px; }
.guide b { color: var(--text); }
</style>
