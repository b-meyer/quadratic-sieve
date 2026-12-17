<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { fmtInt, type Trace } from "../../lib/trace";
import { scaleAt } from "../../lib/scaling";
import SectionShell from "./SectionShell.vue";
import ScaleStrip from "./ScaleStrip.vue";
import Callout from "./Callout.vue";
import ExponentGrid from "./ExponentGrid.vue";
import SieveBar from "./SieveBar.vue";
import SymMatrix from "./SymMatrix.vue";

const props = defineProps<{ trace: Trace; traces: Trace[]; symbolic?: boolean }>();
const digits = defineModel<number>("digits", { required: true });
const qr = defineModel<boolean>("qr", { required: true });

const rels = computed(() => props.trace.relations);
const fb = computed(() => props.trace.factor_base.map((f) => f.p));
const cutCols = computed(() => props.trace.factor_base.map((f) => !f.kept_by_qr_filter));
const big = computed(() => props.traces[props.traces.length - 1]);
const offsets = computed(() => rels.value.map((r) => r.offset));
const total = computed(() => rels.value.length);

const filled = ref(0);
const playing = ref(false);
const picked = ref(-1);
let timer: number | undefined;
function stop() {
  playing.value = false;
  if (timer !== undefined) clearInterval(timer);
  timer = undefined;
}
function play() {
  if (filled.value >= total.value) filled.value = 0;
  stop();
  playing.value = true;
  timer = window.setInterval(() => {
    filled.value = Math.min(total.value, filled.value + 1);
    if (filled.value >= total.value) stop();
  }, 650);
}
const toggle = () => (playing.value ? stop() : play());
function seek(n: number) {
  stop();
  filled.value = Math.max(0, Math.min(total.value, n));
}
watch(
  () => props.trace,
  () => {
    stop();
    filled.value = 0;
    picked.value = -1;
    play();
  },
  { immediate: true },
);
onBeforeUnmount(stop);

const latest = computed(() => {
  const i = picked.value >= 0 && picked.value < filled.value ? picked.value : filled.value - 1;
  return i >= 0 ? rels.value[i] : null;
});
const parts = computed(() => (latest.value ? latest.value.exponents.map((e, i) => ({ p: fb.value[i], e })).filter((x) => x.e > 0) : []));

const at = computed(() => scaleAt(digits.value, qr.value));
const SW = 300, SH = 150;
const sil = computed(() => {
  const w = at.value.v1.fb, h = at.value.v1.M;
  const s = Math.min((SW - 8) / w, (SH - 8) / h);
  return { rw: w * s, rh: h * s, cw: at.value.fb * s, ch: at.value.M * s };
});
const maxScan = computed(() => Math.max(...props.traces.map((t) => t.sieve.scanned)));
const bar = (n: number) => Math.max(2, (Math.log10(n) / Math.log10(maxScan.value)) * 100);
</script>

<template>
  <SectionShell n="3" kicker="Step 2 · the sieve" title="Slide a window, collect smooth numbers, fill a matrix (M)" id="sec-sieve">
    <template v-if="symbolic">
      <p class="p">
        We slide a window near <span class="mono">√N</span> and keep each smooth <span class="mono">Q(x) = x² mod N</span> as a <b>row</b>, one <b>column</b> per prime, stopping at <b class="mono">M = |FB| + 1</b> rows — strictly more rows than columns.
        At {{ digits }} digits the matrix is far too large to draw cell-by-cell, so here is its shape to scale.
      </p>
      <SymMatrix :digits="digits" :qr="qr" :ref11="{ fb: big.B, M: big.M }" />
    </template>
    <template v-else>
    <p class="p">
      Now we manufacture candidates. For <span class="mono">x = ⌊√N⌋ + k</span> (k = 0, 1, 2, …) compute <span class="mono">Q(x) = x² mod N</span> — which equals <span class="mono">x² − N</span> while x² &lt; 2N.
      By construction <span class="mono">x² ≡ Q(x) (mod N)</span>, so Q is a "free" square modulo N. Whenever Q factors completely over our {{ trace.B }} primes, we write its exponents as a new <b>row</b> of a matrix, one <b>column</b> per prime.
      We stop at <b class="mono">M = |FB| + 1 = {{ trace.M }}</b> rows: strictly more rows than columns, which is exactly what guarantees a dependency in step 3.
    </p>

    <div class="controls">
      <div class="control-group">
        <button @click="seek(0)" title="Reset">⏮</button>
        <button @click="seek(filled - 1)" title="Back one row">◀</button>
        <button class="primary" style="min-width: 78px" @click="toggle">{{ playing ? "⏸ Pause" : "▶ Play" }}</button>
        <button @click="seek(filled + 1)" title="Next row">▶|</button>
        <button @click="seek(total)" title="Fill all">⏭</button>
      </div>
      <input class="scrub" type="range" min="0" :max="total" :value="filled" @input="seek(Number(($event.target as HTMLInputElement).value))" aria-label="rows filled" />
      <span class="mono dim">{{ filled }} / {{ trace.M }} rows</span>
    </div>

    <div>
      <div class="label" style="margin-bottom: 4px">
        The window: {{ trace.sieve.scanned.toLocaleString() }} values of x scanned, {{ trace.sieve.relations_found }} were smooth (1 in {{ Math.round(1 / trace.sieve.hit_rate).toLocaleString() }})
      </div>
      <SieveBar :offsets="offsets" :scanned="trace.sieve.scanned" :filled="filled" @seek="seek" />
    </div>

    <div class="layout">
      <div class="gridbox">
        <ExponentGrid :fb="fb" :rels="rels" :filled="filled" :rows="trace.M" :active="filled - 1" :selected="picked" :cut-cols="qr ? cutCols : []" :max-height="420" @pick="picked = $event" />
        <div class="dim cap">{{ trace.M }} rows × {{ trace.B }} columns, drawn to scale. Solid = odd exponent, tinted = even.{{ qr ? " Red columns are the primes the v2 filter drops." : "" }}</div>
      </div>
      <div class="side">
        <div class="label">{{ picked >= 0 ? "Selected row" : "Latest row" }}</div>
        <template v-if="latest">
          <div class="mono kv">x = ⌊√N⌋ + {{ latest.offset }} = <b>{{ fmtInt(latest.x) }}</b></div>
          <div class="mono kv">x² = {{ latest.m }}·N + <b>{{ fmtInt(latest.q) }}</b></div>
          <div class="mono kv">Q(x) = <b>{{ fmtInt(latest.q) }}</b> =</div>
          <div class="facts">
            <template v-for="(x, i) in parts" :key="x.p"><span v-if="i" class="dim">·</span><span class="chip" :class="{ accent: x.e & 1 }">{{ x.p }}<sup v-if="x.e > 1">{{ x.e }}</sup></span></template>
          </div>
          <div class="mono dim">parity: {{ latest.parity.join("") }}</div>
        </template>
        <div v-else class="dim">Press play: each smooth Q becomes one row.</div>
      </div>
    </div>

    <Callout kind="why" title="Why start near √N, not at small x?">
      Write <span class="mono">x = √N + k</span>. Then <span class="mono">x² − N ≈ 2k√N</span>: the smallest possible values sit right next to √N.
      Small numbers are <i>much</i> more likely to be smooth than numbers near N, so this is where the harvest is richest.
      Below √N we have x² &lt; N, so <span class="mono">Q = x²</span> is already a perfect square whose X and Y are equal — a trivial pair. Far above it, <span class="mono">x² mod N</span> wraps around to arbitrary residues the size of N, which almost never factor over a small base.
      Here the rows land at offsets {{ offsets[0] }}…{{ offsets[offsets.length - 1] }} above ⌊√N⌋ = {{ fmtInt(trace.sqrt_n) }}.
    </Callout>

    <Callout kind="v2" title="Log-sieve with Tonelli–Shanks instead of trial division">
      Today every candidate is divided by every prime. A real sieve flips it: for each prime <span class="mono">p</span>, solve <span class="mono">x² ≡ N (mod p)</span> <i>once</i> (Tonelli–Shanks gives the two roots),
      then stride across the whole window in steps of <span class="mono">p</span> adding <span class="mono">log p</span> to an array. Positions whose total reaches <span class="mono">log Q(x)</span> are smooth.
      Divisions become cheap additions, and only the few likely winners are ever factored.
    </Callout>

    </template>
    <ScaleStrip v-model:digits="digits" v-model:qr="qr" :trace-digits="trace.digits" show-filter>
      <div class="kpis">
        <div><span class="label">rows M = |FB| + 1</span><b>{{ at.M.toLocaleString() }}</b></div>
        <div><span class="label">columns |FB|</span><b>{{ at.fb.toLocaleString() }}</b></div>
        <div><span class="label">matrix cells</span><b :class="{ hl: qr }">{{ at.cells.toLocaleString() }}</b><small v-if="qr">v1: {{ at.v1.cells.toLocaleString() }}</small></div>
      </div>
      <div class="silrow">
        <svg :width="SW" :height="SH" role="img" aria-label="matrix size to scale">
          <rect x="4" y="4" :width="sil.rw" :height="sil.rh" fill="var(--fail-bg)" stroke="var(--fail)" stroke-dasharray="4 3" />
          <rect x="4" y="4" :width="sil.cw" :height="sil.ch" fill="var(--accent-soft)" stroke="var(--accent)" stroke-width="1.5" />
        </svg>
        <div class="dim sil-note">
          The matrix at {{ digits }} digits, to scale: {{ at.M.toLocaleString() }} × {{ at.fb.toLocaleString() }}.
          <span v-if="qr">The dashed outline is v1; the QR filter keeps about a quarter of the cells.</span>
          <span v-else>Switch to v2 to see the filtered outline.</span>
          The window needed grows far faster than the matrix — rows come from ever-rarer smooth values:
        </div>
      </div>
      <table class="obs">
        <thead><tr><th>N (recorded run)</th><th>rows × cols</th><th>x values scanned</th><th></th><th class="num">hit rate</th></tr></thead>
        <tbody>
          <tr v-for="t in traces" :key="t.id" :class="{ cur: t.id === trace.id }">
            <td class="mono">{{ fmtInt(t.n) }}</td>
            <td class="mono">{{ t.M }} × {{ t.B }}</td>
            <td class="mono num">{{ t.sieve.scanned.toLocaleString() }}</td>
            <td style="width: 28%"><div class="sbar"><i :style="{ width: bar(t.sieve.scanned) + '%' }"></i></div></td>
            <td class="mono num">1 in {{ Math.round(1 / t.sieve.hit_rate).toLocaleString() }}</td>
          </tr>
        </tbody>
      </table>
    </ScaleStrip>
  </SectionShell>
</template>

<style scoped>
.p { margin: 0; font-size: 15px; line-height: 1.65; color: var(--text-dim); max-width: 780px; }
.p b { color: var(--text); }
.dim { color: var(--text-faint); font-size: 12px; }
.scrub { flex: 1 1 160px; min-width: 100px; }
.layout { display: grid; grid-template-columns: minmax(0, 1fr) 240px; gap: 16px; align-items: start; }
@media (max-width: 800px) { .layout { grid-template-columns: 1fr; } }
.gridbox { padding: 12px; border: 1px solid var(--border-soft); border-radius: 14px; background: var(--bg-elev); min-width: 0; }
.cap { margin-top: 8px; }
.side { border: 1px solid var(--border-soft); border-radius: 14px; padding: 12px 14px; background: var(--bg-elev); font-size: 12.5px; display: flex; flex-direction: column; gap: 6px; }
.kv { font-size: 12px; color: var(--text-dim); word-break: break-all; }
.kv b { color: var(--text); }
.facts { display: flex; gap: 5px; flex-wrap: wrap; align-items: center; }
.kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
.kpis > div { display: flex; flex-direction: column; gap: 2px; padding: 8px 12px; border: 1px solid var(--border-soft); border-radius: 10px; background: var(--panel); }
.kpis b { font-size: 22px; letter-spacing: -.02em; font-variant-numeric: tabular-nums; }
.kpis b.hl { color: var(--pass); }
.kpis small { color: var(--text-faint); font-size: 11px; }
.silrow { display: flex; gap: 18px; align-items: center; flex-wrap: wrap; }
.sil-note { flex: 1 1 220px; font-size: 12.5px; line-height: 1.5; color: var(--text-dim); }
.obs { font-size: 12.5px; }
.obs th { position: static; background: transparent; font-size: 11px; padding: 6px 8px; }
.obs td { padding: 6px 8px; }
.obs tr.cur { background: var(--accent-soft); }
.sbar { height: 6px; border-radius: 3px; background: var(--bg-elev-2); }
.sbar i { display: block; height: 100%; border-radius: 3px; background: var(--accent); }
</style>
