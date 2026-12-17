<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import type { Trace } from "../../lib/trace";
import ExponentGrid from "./ExponentGrid.vue";
import SieveBar from "./SieveBar.vue";

const props = defineProps<{ trace: Trace }>();

const rels = computed(() => props.trace.relations);
const fb = computed(() => props.trace.factor_base.map((f) => f.p));
const cutCols = computed(() => props.trace.factor_base.map((f) => !f.kept_by_qr_filter));
const offsets = computed(() => rels.value.map((r) => r.offset));
const total = computed(() => rels.value.length);

const filled = ref(0);
const playing = ref(false);
const speed = ref(700);
const picked = ref(-1);
const showCut = ref(false);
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
  }, speed.value);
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
    showCut.value = false;
    play();
  },
  { immediate: true },
);
watch(speed, () => playing.value && play());
onBeforeUnmount(stop);

const latest = computed(() => {
  const i = picked.value >= 0 && picked.value < filled.value ? picked.value : filled.value - 1;
  return i >= 0 ? rels.value[i] : null;
});
const activeRow = computed(() => filled.value - 1);
const windowPos = computed(() => (filled.value ? rels.value[filled.value - 1].offset + 1 : 0));
const nonQrUsed = computed(() => props.trace.factor_base.filter((f) => !f.kept_by_qr_filter && f.relations_using > 0).length);
const maxUse = computed(() => Math.max(1, ...props.trace.factor_base.map((f) => f.relations_using)));
const factors = (e: number[]) => e.map((x, i) => ({ p: fb.value[i], e: x })).filter((x) => x.e > 0);
</script>

<template>
  <section class="card" id="stage-a">
    <div class="row">
      <div>
        <div class="eyebrow">Stage A · spec stages 3–4</div>
        <h2 style="font-size: 18px; margin-top: 2px"><span class="stage-no">A</span>The window fills the exponent matrix</h2>
      </div>
      <div class="spacer"></div>
      <span class="chip accent">{{ filled }} / {{ trace.M }} rows</span>
      <span class="chip">{{ trace.B }} columns</span>
      <span class="chip">grid {{ trace.M }} × {{ trace.B }} (to scale)</span>
    </div>
    <p class="card-sub" style="margin: 6px 0 12px; max-width: 880px">
      The sieve walks <code>x = ⌊√N⌋ + offset</code> and keeps every <code>Q(x) = x² mod N</code> that factors completely over the {{ trace.B }}-prime factor base.
      Each kept relation becomes the next row; cells hold the exponent of that prime
      (<span class="chip accent" style="padding: 0 6px">solid</span> = odd, parity 1 ·
      <span class="chip accent" style="padding: 0 6px; opacity: .65">tinted</span> = even, parity 0). Replay of the real run; hover cells for details.
    </p>

    <div class="controls" style="margin-bottom: 10px">
      <div class="control-group">
        <button @click="seek(0)" title="Reset">⏮</button>
        <button @click="seek(filled - 1)" title="Remove last row">◀</button>
        <button class="primary" style="min-width: 78px" @click="toggle">{{ playing ? "⏸ Pause" : "▶ Play" }}</button>
        <button @click="seek(filled + 1)" title="Add next relation">▶|</button>
        <button @click="seek(total)" title="Fill everything">⏭</button>
      </div>
      <select v-model.number="speed" title="Replay speed">
        <option :value="1100">slow</option>
        <option :value="700">normal</option>
        <option :value="250">fast</option>
        <option :value="80">very fast</option>
      </select>
      <input class="scrub" type="range" min="0" :max="total" :value="filled" @input="seek(Number(($event.target as HTMLInputElement).value))" />
      <label class="chk"><input type="checkbox" v-model="showCut" /> mark columns with (N/p) = −1</label>
    </div>

    <div class="label" style="margin-bottom: 4px">
      Sieve window · scanned {{ trace.sieve.scanned.toLocaleString() }} values of x → {{ trace.sieve.relations_found }} smooth (1 in {{ Math.round(1 / trace.sieve.hit_rate).toLocaleString() }}) · cursor at offset {{ windowPos }}
    </div>
    <SieveBar :offsets="offsets" :scanned="trace.sieve.scanned" :filled="filled" @seek="seek" />
    <div class="dim" style="margin: 4px 0 14px">
      The bar is the whole window, ticks are accepted relations (click to jump). Rejected candidates are not stored in the trace.
    </div>

    <div class="layout">
      <div class="grid-col">
        <ExponentGrid :fb="fb" :rels="rels" :filled="filled" :rows="trace.M" :active="activeRow" :selected="picked" :cut-cols="showCut ? cutCols : []" @pick="picked = $event" />
      </div>
      <aside class="side">
        <div class="box">
          <div class="label">{{ picked >= 0 ? "Selected row" : "Latest row" }}</div>
          <template v-if="latest">
            <div class="mono kv"><span>x</span> = ⌊√N⌋ + {{ latest.offset }} = <b>{{ latest.x }}</b></div>
            <div class="mono kv"><span>x²</span> = {{ latest.m }}·N + <b>{{ latest.q }}</b></div>
            <div class="mono kv"><span>Q(x)</span> = x² mod N = <b>{{ latest.q }}</b></div>
            <div class="facts">
              <span v-for="f in factors(latest.exponents)" :key="f.p" class="chip" :class="{ accent: f.e & 1 }">{{ f.p }}<sup v-if="f.e > 1">{{ f.e }}</sup></span>
            </div>
            <div class="mono dim" style="word-break: break-all">exponents {{ latest.exponents.join(" ") }}</div>
            <div class="mono dim" style="word-break: break-all">parity (mod 2) {{ latest.parity.join("") }}</div>
          </template>
          <div v-else class="dim">Press play, or drag the slider, to start filling rows.</div>
        </div>
        <div class="box">
          <div class="label">Why B and M matter here</div>
          <div class="dim" style="line-height: 1.5">
            <b>B = {{ trace.B }}</b> sets the number of columns; <b>M = {{ trace.M }}</b> the rows. A bigger B makes smooth values more common (fewer x to scan) but needs more rows and a bigger matrix.
            This run scanned <b>{{ trace.sieve.scanned.toLocaleString() }}</b> values for <b>{{ trace.M }}</b> rows.
          </div>
        </div>
      </aside>
    </div>

    <div class="cols">
      <div class="label" style="margin-bottom: 6px">Factor-base columns · how many relations use each prime</div>
      <div class="bars">
        <div v-for="f in trace.factor_base" :key="f.p" class="bar" :title="'(N/' + f.p + ') = ' + f.legendre + ' · used by ' + f.relations_using + ' relations'">
          <div class="fill" :class="{ cut: !f.kept_by_qr_filter, zero: f.relations_using === 0 }" :style="{ height: 4 + (f.relations_using / maxUse) * 44 + 'px' }"></div>
          <div class="lbl mono" :class="{ cutl: !f.kept_by_qr_filter }">{{ f.p }}</div>
        </div>
      </div>
      <div class="legend" style="margin-top: 6px">
        <span class="legend-item" style="cursor: default"><i class="dot" style="background: var(--accent)"></i>(N/p) ≠ −1: kept by a QR filter</span>
        <span class="legend-item" style="cursor: default"><i class="dot" style="background: var(--fail)"></i>(N/p) = −1: {{ trace.sieve.non_qr_columns }} of {{ trace.B }} columns ({{ nonQrUsed }} still used by relations with x² ≥ 2N)</span>
        <span class="legend-item" style="cursor: default">{{ trace.sieve.unused_columns }} columns never used at all</span>
        <span class="legend-item" style="cursor: default">{{ trace.sieve.qr_compatible_relations }} / {{ trace.sieve.relations_found }} relations would survive the filter</span>
      </div>
    </div>
  </section>
</template>

<style scoped>
.layout { display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 18px; align-items: start; }
@media (max-width: 980px) { .layout { grid-template-columns: 1fr; } }
.grid-col { min-width: 0; padding: 10px; border: 1px solid var(--border-soft); border-radius: 12px; background: var(--bg-elev); }
.side { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
.box { border: 1px solid var(--border-soft); border-radius: 10px; padding: 10px 12px; background: var(--bg-elev); font-size: 12.5px; }
.box .label { margin-bottom: 6px; }
.kv { font-size: 12px; word-break: break-all; color: var(--text-dim); }
.kv span { color: var(--accent); font-weight: 700; }
.kv b { color: var(--text); }
.facts { display: flex; gap: 5px; flex-wrap: wrap; margin: 8px 0 4px; }
.dim { color: var(--text-faint); font-size: 12px; }
.scrub { flex: 1 1 200px; min-width: 120px; }
.chk { font-size: 12px; color: var(--text-dim); display: inline-flex; gap: 5px; align-items: center; cursor: pointer; }
.cols { margin-top: 16px; padding: 12px 14px; border: 1px solid var(--border-soft); border-radius: 12px; background: var(--bg-elev); }
.bars { display: flex; gap: 3px; align-items: flex-end; overflow-x: auto; padding-bottom: 2px; }
.bar { display: flex; flex-direction: column; align-items: center; min-width: 20px; }
.fill { width: 14px; border-radius: 3px 3px 0 0; background: var(--accent); }
.fill.cut { background: var(--fail); }
.fill.zero { opacity: .35; }
.lbl { font-size: 9.5px; color: var(--text-faint); margin-top: 2px; }
.lbl.cutl { color: var(--fail); }
</style>
