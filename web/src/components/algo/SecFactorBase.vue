<script setup lang="ts">
import { computed } from "vue";
import { fmtInt, type Trace } from "../../lib/trace";
import { MAX_DIGITS, MIN_DIGITS, scaleAt, fmtCount } from "../../lib/scaling";
import SectionShell from "./SectionShell.vue";
import ScaleStrip from "./ScaleStrip.vue";
import Callout from "./Callout.vue";
import SymBand from "./SymBand.vue";

const props = defineProps<{ trace: Trace; traces: Trace[]; symbolic?: boolean }>();
const digits = defineModel<number>("digits", { required: true });
const qr = defineModel<boolean>("qr", { required: true });

const fb = computed(() => props.trace.factor_base);
const sample = computed(() => props.trace.relations[0]);
const sampleParts = computed(() => sample.value.exponents.map((e, i) => ({ p: fb.value[i].p, e })).filter((x) => x.e > 0));
const at = computed(() => scaleAt(digits.value, qr.value));
const v1 = computed(() => scaleAt(digits.value, false));
const big = computed(() => props.traces[props.traces.length - 1]);

/* B(d) curve */
const W = 520, H = 170, mL = 40, mR = 10, mT = 10, mB = 26;
const ds = Array.from({ length: MAX_DIGITS - MIN_DIGITS + 1 }, (_, i) => i + MIN_DIGITS);
const X = (d: number) => mL + ((d - MIN_DIGITS) / (MAX_DIGITS - MIN_DIGITS)) * (W - mL - mR);
const Y = (v: number) => mT + (1 - Math.log10(Math.max(1, v)) / Math.log10(10000)) * (H - mT - mB);
const line = (f: (d: number) => number) => ds.map((d, i) => (i ? "L" : "M") + X(d).toFixed(1) + " " + Y(f(d)).toFixed(1)).join(" ");
const curveV1 = computed(() => line((d) => scaleAt(d, false).B));
const curveQr = computed(() => line((d) => scaleAt(d, true).fb));
const tickY = [1, 10, 100, 1000, 10000];
const tickX = [5, 10, 20, 30, 40, 50];
</script>

<template>
  <SectionShell n="2" kicker="Step 1 · the factor base" title="Choose a small toolkit of primes (B)" id="sec-fb">
    <template v-if="symbolic">
      <p class="p">
        We factor lots of <i>other</i> numbers and keep the ones that are <b>B-smooth</b> over the factor base — the first <b class="mono">B</b> primes.
        Projected to {{ digits }} digits the formula gives <b class="mono">B = {{ at.B.toLocaleString() }}</b> primes{{ qr ? ', ≈ ' + at.fb.toLocaleString() + ' after the QR filter' : '' }} — far too many to list, so here is the band symbolically.
      </p>
      <SymBand :digits="digits" :qr="qr" :ref11="{ B: big.B, fb: big.B }" />
    </template>
    <template v-else>
    <p class="p">
      We will not try to factor <i>N</i>. We factor lots of <i>other</i> numbers, and we only want the ones that fall apart completely into a few small primes.
      A number that factors entirely over a chosen set of primes is called <b>B-smooth</b>; the set is the <b>factor base</b>, and <b class="mono">B</b> is how many primes it holds.
      For N = {{ fmtInt(trace.n) }} the formula gives <b class="mono">B = {{ trace.B }}</b>: the first {{ trace.B }} primes.
    </p>

    <div class="fbbox">
      <div class="label">Factor base for N = {{ fmtInt(trace.n) }}</div>
      <div class="primes">
        <div v-for="f in fb" :key="f.p" class="pr" :class="{ cut: !f.kept_by_qr_filter, struck: qr && !f.kept_by_qr_filter }" :title="'(N/' + f.p + ') = ' + f.legendre + ' · used by ' + f.relations_using + ' of ' + trace.relations.length + ' rows'">
          <b class="mono">{{ f.p }}</b>
          <small>{{ f.p === 2 ? "always kept" : f.legendre === 1 ? "residue ✓" : f.legendre === 0 ? "divides N" : "non-residue" }}</small>
        </div>
      </div>
      <div class="ex">
        Example: Q = <b class="mono">{{ fmtInt(sample.q) }}</b> = 
        <template v-for="(x, i) in sampleParts" :key="x.p"><template v-if="i"> · </template><b class="mono">{{ x.p }}<sup v-if="x.e > 1">{{ x.e }}</sup></b></template>
        — every prime is in the factor base, so it is {{ trace.B }}-smooth and gets recorded.
        A number with even one prime factor outside the base is thrown away.
      </div>
    </div>

    <div class="two">
      <div class="mini"><b>B too small</b><span>Few numbers are smooth, so the sieve must scan a huge window before it finds enough rows.</span></div>
      <div class="mini"><b>B too big</b><span>Smooth numbers are plentiful, but the matrix has B columns and ≈ B rows: its size grows as B².</span></div>
    </div>

    <Callout kind="v2" title="Quadratic-residue (Legendre) filter">
      A prime <span class="mono">p</span> can divide <span class="mono">x² − N</span> only if <span class="mono">x² ≡ N (mod p)</span> has a solution, i.e. the Legendre symbol <span class="mono">(N/p) = 1</span>.
      About half of all primes fail that test, so v2 drops them — the {{ trace.sieve.non_qr_columns }} red primes above — and the matrix loses half its columns.
      <span v-if="trace.sieve.qr_compatible_relations < trace.sieve.relations_found">
        (Spec v1 reduces <span class="mono">x² mod N</span>, which wraps around N, so on this small N the "cut" primes still appear in {{ trace.sieve.relations_found - trace.sieve.qr_compatible_relations }} of {{ trace.sieve.relations_found }} rows; a v2 sieve stays in the <span class="mono">x² − N</span> range where the filter is exact — in the {{ big.digits }}-digit trace {{ big.sieve.qr_compatible_relations }}/{{ big.sieve.relations_found }} rows survive.)
      </span>
      <span v-else>Here all {{ trace.sieve.relations_found }} rows would survive the filter.</span>
    </Callout>

    </template>
    <ScaleStrip v-model:digits="digits" v-model:qr="qr" :trace-digits="trace.digits" show-filter>
      <div class="formula mono">
        B = trunc(1.25 · L(N)<sup>√2/4</sup>),&nbsp; L(N) = e<sup>√(ln N · ln ln N)</sup> = {{ fmtCount(at.L) }}
      </div>
      <div class="kpis">
        <div><span class="label">B (primes)</span><b>{{ at.B.toLocaleString() }}</b></div>
        <div><span class="label">columns |FB|</span><b :class="{ hl: qr }">{{ at.fb.toLocaleString() }}</b><small v-if="qr">v1: {{ v1.fb.toLocaleString() }}</small></div>
        <div><span class="label">largest prime</span><b>{{ at.maxPrime.toLocaleString() }}</b></div>
      </div>
      <svg :viewBox="'0 0 ' + W + ' ' + H" class="chart-svg" role="img" aria-label="B against digits">
        <g v-for="t in tickY" :key="t"><line class="grid-line" :x1="mL" :x2="W - mR" :y1="Y(t)" :y2="Y(t)" /><text class="axis-text" :x="mL - 6" :y="Y(t) + 3" text-anchor="end">{{ t }}</text></g>
        <text v-for="t in tickX" :key="t" class="axis-text" :x="X(t)" :y="H - 8" text-anchor="middle">{{ t }}</text>
        <path :d="curveV1" fill="none" stroke="var(--accent)" stroke-width="2" />
        <path :d="curveQr" fill="none" stroke="var(--pass)" stroke-width="2" stroke-dasharray="5 4" />
        <line :x1="X(digits)" :x2="X(digits)" :y1="mT" :y2="H - mB" stroke="var(--c3)" stroke-opacity=".6" />
        <circle :cx="X(digits)" :cy="Y(at.fb)" r="5" fill="var(--c3)" />
        <path v-for="t in traces" :key="t.id" :d="'M' + X(Math.min(MAX_DIGITS, Math.max(MIN_DIGITS, t.digits))) + ' ' + (Y(t.B) - 6) + ' l5 6 l-5 6 l-5 -6 z'" fill="var(--text-dim)" />
      </svg>
      <div class="legend">
        <span class="legend-item" style="cursor: default"><i class="dot" style="background: var(--accent)"></i>B, spec v1</span>
        <span class="legend-item" style="cursor: default"><i class="dot" style="background: var(--pass)"></i>|FB| with the QR filter (≈ half)</span>
        <span class="legend-item" style="cursor: default">◆ B actually used in our recorded runs</span>
      </div>
      <div class="note">B grows <b>sub-exponentially</b>: ≈ {{ scaleAt(5, false).B }} primes at 5 digits, {{ scaleAt(20, false).B }} at 20, {{ scaleAt(50, false).B }} at 50 — far slower than √N.</div>
    </ScaleStrip>
  </SectionShell>
</template>

<style scoped>
.p { margin: 0; font-size: 15px; line-height: 1.65; color: var(--text-dim); max-width: 780px; }
.p b, .p i { color: var(--text); }
.fbbox { border: 1px solid var(--border-soft); border-radius: 14px; padding: 16px 18px; background: var(--bg-elev); display: flex; flex-direction: column; gap: 12px; }
.primes { display: flex; flex-wrap: wrap; gap: 8px; }
.pr { min-width: 62px; padding: 8px 10px; border-radius: 10px; text-align: center; background: var(--accent-soft); display: flex; flex-direction: column; gap: 1px; }
.pr b { font-size: 17px; color: var(--accent); }
.pr small { font-size: 10px; color: var(--text-dim); }
.pr.cut { background: var(--fail-bg); }
.pr.cut b { color: var(--fail); }
.pr.struck b { text-decoration: line-through; }
.pr.struck { opacity: .55; }
.ex { font-size: 13px; color: var(--text-dim); line-height: 1.6; }
.ex b { color: var(--text); }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
@media (max-width: 700px) { .two { grid-template-columns: 1fr; } }
.mini { border: 1px solid var(--border-soft); border-radius: 12px; padding: 10px 14px; font-size: 12.5px; color: var(--text-dim); display: flex; flex-direction: column; gap: 2px; }
.mini b { color: var(--text); font-size: 13px; }
.formula { font-size: 12.5px; color: var(--text-dim); }
.kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
.kpis > div { display: flex; flex-direction: column; gap: 2px; padding: 8px 12px; border: 1px solid var(--border-soft); border-radius: 10px; background: var(--panel); }
.kpis b { font-size: 22px; letter-spacing: -.02em; font-variant-numeric: tabular-nums; }
.kpis b.hl { color: var(--pass); }
.kpis small { color: var(--text-faint); font-size: 11px; }
.note { font-size: 12.5px; color: var(--text-dim); }
.note b { color: var(--text); }
</style>
