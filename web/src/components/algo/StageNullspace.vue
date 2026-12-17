<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { bitsOf, type SquarePair, type Trace } from "../../lib/trace";
import ElimMatrix from "./ElimMatrix.vue";
import ExponentGrid from "./ExponentGrid.vue";
import BitStrip from "./BitStrip.vue";

const props = defineProps<{ trace: Trace }>();
/** indices of the chosen null-space basis vectors; their XOR is the dependency with index Σ 2^j. */
const chosen = defineModel<number[]>("chosen", { required: true });

const el = computed(() => props.trace.elimination);
const fb = computed(() => props.trace.factor_base.map((f) => f.p));
const rels = computed(() => props.trace.relations);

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

const done = computed(() => frame.value >= el.value.cols);
const matrix = computed(() => el.value.frames[frame.value]);
const lastStep = computed(() => (frame.value > 0 ? el.value.steps[frame.value - 1] : null));
const pivotsSoFar = computed(() => el.value.steps.slice(0, frame.value).filter((s) => s.pivot_row >= 0).length);

function play() {
  if (done.value) frame.value = 0;
  stop();
  playing.value = true;
  timer = window.setInterval(
    () => {
      frame.value = Math.min(el.value.cols, frame.value + 1);
      if (frame.value >= el.value.cols) stop();
    },
    el.value.cols > 40 ? 90 : 300,
  );
}
const toggle = () => (playing.value ? stop() : play());
function setFrame(n: number) {
  stop();
  frame.value = Math.max(0, Math.min(el.value.cols, n));
}

const stepText = computed(() => {
  const s = lastStep.value;
  if (!s) return "Parity matrix A (mod 2): one row per factor-base prime, one column per relation.";
  if (s.pivot_row < 0) return "Column " + (s.col + 1) + ": no 1 at or below the current pivot row → free column (it parameterises a null-space vector).";
  const sw = s.swap_from >= 0 ? "swap row R" + (s.swap_from + 1) + " up to R" + (s.pivot_row + 1) + ", " : "";
  const cl = s.cleared.length ? "XOR it into " + s.cleared.map((r) => "R" + (r + 1)).join(", ") + " to clear the column" : "no other row has a 1 here";
  return "Column " + (s.col + 1) + ": pivot in row R" + (s.pivot_row + 1) + " — " + sw + cl + ".";
});

function toggleBasis(j: number) {
  const s = new Set(chosen.value);
  if (s.has(j)) s.delete(j);
  else s.add(j);
  chosen.value = [...s].sort((a, b) => a - b);
}
const depIndex = computed(() => chosen.value.reduce((a, j) => a + 2 ** j, 0));
const pair = computed<SquarePair | null>(() => props.trace.square_pairs.find((p) => p.dep_index === depIndex.value) ?? null);
const sel = computed(() => pair.value?.relations ?? []);
const sums = computed(() => pair.value?.summed_exponents ?? []);
const selBits = computed(() => bitsOf(sel.value, el.value.cols));
function useFirst() {
  const idx = props.trace.first_split_dep;
  if (idx === null) return;
  chosen.value = el.value.null_space.map((_, j) => j).filter((j) => (idx >> j) & 1);
}
</script>

<template>
  <section class="card" id="stage-b">
    <div class="row">
      <div>
        <div class="eyebrow">Stage B · spec stage 5</div>
        <h2 style="font-size: 18px; margin-top: 2px"><span class="stage-no">B</span>The parity matrix reduces into its GF(2) null space</h2>
      </div>
      <div class="spacer"></div>
      <span class="chip pass">rank {{ el.rank }}</span>
      <span class="chip warn">nullity {{ el.nullity }}</span>
      <span class="chip">{{ el.cols }} relations − rank {{ el.rank }}</span>
    </div>
    <p class="card-sub" style="margin: 6px 0 12px; max-width: 880px">
      Transpose Stage A and keep only parities: <code>A[i][j] = eⱼ[i] mod 2</code> ({{ el.rows }} primes × {{ el.cols }} relations).
      Gauss–Jordan elimination over GF(2) (row XOR) finds <span class="chip pass">pivot</span> and <span class="chip warn">free</span> columns; each free column gives one null-space vector —
      a set of relations whose exponents add up to all-even.
    </p>

    <div class="controls" style="margin-bottom: 8px">
      <div class="control-group">
        <button @click="setFrame(0)" title="Back to A">⏮</button>
        <button @click="setFrame(frame - 1)">◀</button>
        <button class="primary" style="min-width: 78px" @click="toggle">{{ playing ? "⏸ Pause" : "▶ Replay" }}</button>
        <button @click="setFrame(frame + 1)">▶|</button>
        <button @click="setFrame(el.cols)">⏭ jump to RREF</button>
      </div>
      <input class="scrub" type="range" min="0" :max="el.cols" :value="frame" @input="setFrame(Number(($event.target as HTMLInputElement).value))" />
      <span class="mono dim">column {{ frame }} / {{ el.cols }} · {{ pivotsSoFar }} pivots · {{ frame - pivotsSoFar }} free</span>
    </div>
    <div class="step-text">{{ stepText }}</div>
    <div class="mat"><ElimMatrix :matrix="matrix" :steps="el.steps" :frame="frame" :cols="el.cols" /></div>
    <div class="dim" style="margin-top: 6px">
      {{ el.rows }} × {{ el.cols }}, drawn to scale; rows are labelled by position because elimination swaps them.
      Pivot columns: {{ el.pivot_columns.map((c) => c + 1).join(", ") }} · free columns: {{ el.free_columns.map((c) => c + 1).join(", ") || "none" }}.
    </div>

    <div v-if="el.nullity > 0" class="nulls">
      <div class="basis">
        <div class="row" style="margin-bottom: 6px">
          <div class="label">Null-space basis v₁ … v{{ el.nullity }} (one per free column)</div>
          <div class="spacer"></div>
          <button :disabled="trace.first_split_dep === null || !done" @click="useFirst" title="The first dependency in spec order that splits N">★ first splitting dependency</button>
          <button :disabled="!chosen.length" @click="chosen = []">clear</button>
        </div>
        <div v-if="!done" class="chip warn" style="margin-bottom: 8px">finish the reduction (⏭ jump to RREF) to read off the null space</div>
        <div class="basis-list" :class="{ off: !done }">
          <label v-for="(b, j) in el.null_space" :key="j" class="b-row" :class="{ on: chosen.includes(j) }">
            <input type="checkbox" :checked="chosen.includes(j)" :disabled="!done" @change="toggleBasis(j)" />
            <span class="b-name mono">{{ b.name }}</span>
            <span class="b-info mono">free col {{ b.free_column + 1 }} · |S|={{ b.relations.length }}</span>
            <span class="b-strip"><BitStrip :bits="bitsOf(b.relations, el.cols)" :free-cols="[b.free_column]" /></span>
          </label>
        </div>
      </div>

      <div class="combo">
        <div class="label">Selected dependency S = {{ chosen.length ? chosen.map((j) => "v" + (j + 1)).join(" ⊕ ") : "∅" }}</div>
        <div class="dim" style="margin-bottom: 6px">spec dependency index i = {{ depIndex || "—" }}</div>
        <BitStrip v-if="sel.length" :bits="selBits" color="pass" />
        <div v-else-if="chosen.length" class="dim">This combination (i = {{ depIndex }}) is not stored in the trace: it records every basis vector and dependencies 1…64.</div>
        <div v-else class="dim">Tick one or more basis vectors — the XOR of null-space vectors is again a null-space vector.</div>
        <div v-if="sel.length" class="dim" style="margin-top: 4px">{{ sel.length }} relations: {{ sel.map((j) => "#" + (j + 1)).join(", ") }}</div>
      </div>
    </div>
    <div v-else class="empty">No null space in this trace.</div>

    <div v-if="sel.length" class="why">
      <div>
        <div class="label" style="margin-bottom: 6px">Those rows, highlighted in the Stage A grid</div>
        <div class="gbox"><ExponentGrid :fb="fb" :rels="rels" :filled="rels.length" :rows="rels.length" :highlight="sel" :max-height="340" /></div>
      </div>
      <div>
        <div class="label" style="margin-bottom: 6px">Σ exponents over the selected rows</div>
        <div class="sums">
          <div v-for="(s, i) in sums" :key="i" v-show="s > 0" class="sum" :class="s % 2 === 0 ? 'even' : 'odd'">
            <span class="p mono">{{ fb[i] }}</span><b class="mono">{{ s }}</b><span class="h mono">{{ s % 2 === 0 ? "→ " + fb[i] + "^" + s / 2 : "odd!" }}</span>
          </div>
        </div>
        <div class="verdict" :class="pair?.all_even ? 'pass' : 'fail'">
          {{ pair?.all_even ? "✓ every exponent total is even, so the product of these Q(x) is a perfect square Y²" : "✗ some total is odd" }}
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.scrub { flex: 1 1 200px; min-width: 120px; }
.dim { color: var(--text-faint); font-size: 12px; }
.step-text { font-size: 12.5px; color: var(--text-dim); margin-bottom: 8px; min-height: 20px; }
.mat { padding: 10px; border: 1px solid var(--border-soft); border-radius: 12px; background: var(--bg-elev); }
.nulls { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr); gap: 18px; margin-top: 16px; }
@media (max-width: 980px) { .nulls { grid-template-columns: 1fr; } }
.basis, .combo { border: 1px solid var(--border-soft); border-radius: 12px; padding: 12px; background: var(--bg-elev); min-width: 0; }
.basis-list { display: flex; flex-direction: column; gap: 4px; max-height: 280px; overflow-y: auto; }
.basis-list.off { opacity: .5; }
.b-row { display: grid; grid-template-columns: 18px 36px 150px minmax(0, 1fr); align-items: center; gap: 8px; padding: 3px 6px; border-radius: 8px; cursor: pointer; }
.b-row:hover { background: var(--bg-elev-2); }
.b-row.on { background: var(--pass-bg); }
.b-name { font-weight: 700; }
.b-info { font-size: 11px; color: var(--text-faint); }
.b-strip { min-width: 0; }
.why { display: grid; grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr); gap: 18px; margin-top: 16px; }
@media (max-width: 980px) { .why { grid-template-columns: 1fr; } }
.gbox { padding: 8px; border: 1px solid var(--border-soft); border-radius: 12px; background: var(--bg-elev); }
.sums { display: flex; flex-wrap: wrap; gap: 6px; }
.sum { display: inline-flex; gap: 6px; align-items: baseline; padding: 3px 9px; border-radius: 8px; font-size: 12px; border: 1px solid var(--border-soft); }
.sum .p { color: var(--text-faint); }
.sum.even { background: var(--pass-bg); color: var(--pass); border-color: transparent; }
.sum.odd { background: var(--fail-bg); color: var(--fail); border-color: transparent; }
.sum .h { font-size: 11px; opacity: .8; }
.verdict { margin-top: 10px; font-weight: 650; font-size: 12.5px; }
.verdict.pass { color: var(--pass); }
.verdict.fail { color: var(--fail); }
</style>
