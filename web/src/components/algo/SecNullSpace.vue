<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { bitsOf, fmtInt, type Trace } from "../../lib/trace";
import { elimFeel, fmtBytes, fmtCount, scaleAt } from "../../lib/scaling";
import SectionShell from "./SectionShell.vue";
import ScaleStrip from "./ScaleStrip.vue";
import Callout from "./Callout.vue";
import ElimMatrix from "./ElimMatrix.vue";
import BitStrip from "./BitStrip.vue";
import SymRref from "./SymRref.vue";

const props = defineProps<{ trace: Trace; symbolic?: boolean }>();
const digits = defineModel<number>("digits", { required: true });
const qr = defineModel<boolean>("qr", { required: true });
const dep = defineModel<number>("dep", { required: true });

const el = computed(() => props.trace.elimination);
const fb = computed(() => props.trace.factor_base.map((f) => f.p));

/* replay of the reduction */
const frame = ref(0);
const playing = ref(false);
let timer: number | undefined;
function stop() {
  playing.value = false;
  if (timer !== undefined) clearInterval(timer);
  timer = undefined;
}
watch(
  () => props.trace,
  (t) => {
    stop();
    frame.value = t.elimination.cols;
  },
  { immediate: true },
);
onBeforeUnmount(stop);
function play() {
  if (frame.value >= el.value.cols) frame.value = 0;
  stop();
  playing.value = true;
  timer = window.setInterval(() => {
    frame.value = Math.min(el.value.cols, frame.value + 1);
    if (frame.value >= el.value.cols) stop();
  }, el.value.cols > 40 ? 90 : 320);
}
const toggle = () => (playing.value ? stop() : play());
function setFrame(n: number) {
  stop();
  frame.value = Math.max(0, Math.min(el.value.cols, n));
}
const lastStep = computed(() => (frame.value > 0 ? el.value.steps[frame.value - 1] : null));
const stepText = computed(() => {
  const s = lastStep.value;
  if (!s) return "The parity matrix as we built it: one row per prime, one column per relation.";
  if (s.pivot_row < 0) return "Column " + (s.col + 1) + ": nothing left to pivot on → a free column. Free columns are what produce null-space vectors.";
  const sw = s.swap_from >= 0 ? "swap row R" + (s.swap_from + 1) + " up, " : "";
  const cl = s.cleared.length ? "then XOR it into " + s.cleared.map((r) => "R" + (r + 1)).join(", ") + " to clear the column." : "no other row needs clearing.";
  return "Column " + (s.col + 1) + ": found a pivot in R" + (s.pivot_row + 1) + " — " + sw + cl;
});

/* the selected recipe, shown as exponents → parity → XOR */
const pair = computed(() => props.trace.square_pairs.find((p) => p.dep_index === dep.value) ?? null);
const rows = computed(() => (pair.value ? pair.value.relations.map((i) => props.trace.relations[i]) : []));
const usedCols = computed(() => {
  const idx: number[] = [];
  fb.value.forEach((_, c) => {
    if (rows.value.some((r) => r.exponents[c] > 0)) idx.push(c);
  });
  return idx;
});
const basis = computed(() => el.value.null_space);

const at = computed(() => scaleAt(digits.value, qr.value));
const feel = computed(() => elimFeel(at.value.elimOps));
</script>

<template>
  <SectionShell n="4" kicker="Step 3 · linear algebra" title="Find the dependencies with GF(2)" id="sec-gf2">
    <template v-if="symbolic">
      <p class="p">
        Keep only each exponent's parity and multiplying becomes XOR over <b class="mono">GF(2)</b>. Elimination sorts the columns into an identity pivot block and a thin strip of free columns — the null-space basis.
        At {{ digits }} digits the matrix is enormous, but its block structure is identical to the small grids above.
      </p>
      <SymRref :digits="digits" :qr="qr" />
    </template>
    <template v-else>
    <p class="p">
      We want to multiply some of our Q values together and get a <b>perfect square</b>. A number is a perfect square exactly when <b>every prime appears an even number of times</b> in it.
      So the size of each exponent doesn't matter — only whether it is <b>even (0)</b> or <b>odd (1)</b>. Keep just that parity and multiplying numbers becomes <b>adding exponents mod 2</b>, i.e. XOR.
      We are now doing linear algebra over the two-element field <b class="mono">GF(2)</b>: find a set of rows that XOR to the zero row.
    </p>

    <div class="controls">
      <div class="control-group">
        <button :class="{ active: frame === 0 }" @click="setFrame(0)">Parity matrix</button>
        <button :class="{ active: frame === el.cols }" @click="setFrame(el.cols)">Reduced (RREF)</button>
      </div>
      <button class="primary" @click="toggle">{{ playing ? "⏸ Pause" : "▶ Replay the reduction" }}</button>
      <input class="scrub" type="range" min="0" :max="el.cols" :value="frame" @input="setFrame(Number(($event.target as HTMLInputElement).value))" aria-label="elimination step" />
      <span class="mono dim">column {{ frame }} / {{ el.cols }}</span>
    </div>
    <div class="step">{{ stepText }}</div>
    <div class="matbox">
      <ElimMatrix :matrix="el.frames[frame]" :steps="el.steps" :frame="frame" :cols="el.cols" />
      <div class="dim cap">
        {{ el.rows }} primes × {{ el.cols }} relations (this is the grid from step 2, flipped and reduced mod 2).
        <span class="chip pass">pivot</span> columns {{ el.pivot_columns.map((c) => c + 1).join(", ") }} ·
        <span class="chip warn">free</span> columns {{ el.free_columns.map((c) => c + 1).join(", ") }}.
        rank {{ el.rank }}, so nullity = {{ el.cols }} − {{ el.rank }} = <b>{{ el.nullity }}</b>.
      </div>
    </div>

    <div>
      <div class="label" style="margin-bottom: 6px">Each free column gives one null-space vector — a recipe of rows that XOR to zero (click one)</div>
      <div class="recipes">
        <button v-for="b in basis" :key="b.name" class="rec" :class="{ on: dep === b.dep_index }" @click="dep = b.dep_index">
          <b class="mono">{{ b.name }}</b>
          <span class="strip"><BitStrip :bits="bitsOf(b.relations, el.cols)" :free-cols="[b.free_column]" color="pass" /></span>
          <small class="mono">{{ b.relations.length }} rows</small>
        </button>
      </div>
    </div>

    <div v-if="pair" class="demo">
      <div class="label">Why recipe {{ pair.basis.map((j) => "v" + (j + 1)).join(" ⊕ ") }} works — exponents of its {{ rows.length }} rows</div>
      <div class="tscroll">
        <table class="ex">
          <thead>
            <tr><th>row</th><th>Q(x)</th><th v-for="c in usedCols" :key="c" class="mono">{{ fb[c] }}</th></tr>
          </thead>
          <tbody>
            <tr v-for="r in rows" :key="r.index">
              <td class="mono dim">#{{ r.index + 1 }}</td>
              <td class="mono">{{ fmtInt(r.q) }}</td>
              <td v-for="c in usedCols" :key="c" class="mono" :class="{ odd: r.exponents[c] & 1 }">{{ r.exponents[c] || "·" }}</td>
            </tr>
            <tr class="sum">
              <td colspan="2">total exponent</td>
              <td v-for="c in usedCols" :key="c" class="mono even">{{ pair.summed_exponents[c] }}</td>
            </tr>
            <tr class="sum">
              <td colspan="2">total mod 2 (the XOR)</td>
              <td v-for="c in usedCols" :key="c" class="mono even">{{ pair.summed_exponents[c] % 2 }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="verdict">
        <template v-if="rows.length === 1">✓ This row is already a perfect square on its own — every exponent is even.</template>
        <template v-else>✓ Every column totals an even number, so the product of these {{ rows.length }} values of Q(x) is a perfect square. Odd entries (solid) cancel in pairs.</template>
      </div>
    </div>

    <Callout kind="why" title="Why rows &gt; |FB| guarantees a dependency">
      A matrix with {{ el.cols }} columns (relations) can have rank at most {{ el.rows }} = |FB|. By <i>rank–nullity</i>, nullity = columns − rank ≥ {{ el.cols }} − {{ el.rows }} = <b>{{ el.cols - el.rows }}</b>,
      so a non-zero recipe must exist — one extra row is enough. Collecting a few more rows is cheap insurance: here the nullity is <b>{{ el.nullity }}</b>, and every extra independent recipe is another chance to split N (more on that in step 4).
    </Callout>

    </template>
    <ScaleStrip v-model:digits="digits" v-model:qr="qr" :trace-digits="trace.digits" show-filter>
      <div class="kpis">
        <div><span class="label">matrix</span><b>{{ at.fb.toLocaleString() }} × {{ at.M.toLocaleString() }}</b><small>{{ fmtBytes(at.matrixBytes) }} as bits</small></div>
        <div><span class="label">dense elimination ≈ |FB|³ / 64</span><b>{{ fmtCount(at.elimOps) }}</b><small>64-bit word XORs</small></div>
        <div><span class="label">feels like</span><b :style="{ color: 'var(--' + feel.cls + ')' }">{{ feel.label }}</b><small v-if="qr">v1: {{ fmtCount(scaleAt(digits, false).elimOps) }} XORs</small></div>
      </div>
      <div class="note">
        Gaussian elimination costs about <b>O(|FB|³)</b>: double the columns and the work grows eightfold. Because the QR filter halves |FB| it makes this step roughly <b>8× cheaper</b>.
        Dense elimination is instant through ~20 digits and still fine at 50. The cube eventually bites — at the 10<sup>5</sup>+ columns of 100-digit-plus factorizations — where implementations switch to sparse solvers such as <b>Block Lanczos</b> or <b>Wiedemann</b>, which exploit how few 1s each row has.
      </div>
    </ScaleStrip>
  </SectionShell>
</template>

<style scoped>
.p { margin: 0; font-size: 15px; line-height: 1.65; color: var(--text-dim); max-width: 780px; }
.p b { color: var(--text); }
.dim { color: var(--text-faint); font-size: 12px; }
.scrub { flex: 1 1 140px; min-width: 100px; }
.step { font-size: 13px; color: var(--text-dim); min-height: 20px; margin-top: -6px; }
.matbox { padding: 12px; border: 1px solid var(--border-soft); border-radius: 14px; background: var(--bg-elev); }
.cap { margin-top: 8px; line-height: 1.9; }
.recipes { display: flex; flex-direction: column; gap: 4px; max-height: 260px; overflow-y: auto; }
.rec { display: grid; grid-template-columns: 38px minmax(0, 1fr) 64px; gap: 10px; align-items: center; text-align: left; padding: 5px 10px; border-radius: 10px; }
.rec.on { border-color: var(--pass); background: var(--pass-bg); }
.rec small { color: var(--text-faint); text-align: right; }
.strip { min-width: 0; }
.demo { border: 1px solid var(--border-soft); border-radius: 14px; padding: 14px 16px; background: var(--bg-elev); display: flex; flex-direction: column; gap: 10px; }
.tscroll { overflow-x: auto; }
.ex { width: auto; font-size: 12px; }
.ex th, .ex td { padding: 3px 9px; text-align: center; border-bottom: 1px solid var(--border-soft); position: static; background: transparent; }
.ex td:nth-child(2), .ex th:nth-child(2) { text-align: left; }
.ex td.odd { background: var(--accent); color: #fff; font-weight: 700; }
.ex tr.sum td { border-top: 1px solid var(--border); }
.ex td.even { color: var(--pass); font-weight: 700; background: var(--pass-bg); }
.verdict { font-size: 13px; color: var(--pass); font-weight: 600; }
.kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
.kpis > div { display: flex; flex-direction: column; gap: 2px; padding: 8px 12px; border: 1px solid var(--border-soft); border-radius: 10px; background: var(--panel); }
.kpis b { font-size: 19px; letter-spacing: -.02em; font-variant-numeric: tabular-nums; }
.kpis small { color: var(--text-faint); font-size: 11px; }
.note { font-size: 12.5px; color: var(--text-dim); line-height: 1.6; }
.note b { color: var(--text); }
</style>
