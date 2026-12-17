<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import SecIdea from "../components/algo/SecIdea.vue";
import SecFactorBase from "../components/algo/SecFactorBase.vue";
import SecSieve from "../components/algo/SecSieve.vue";
import SecNullSpace from "../components/algo/SecNullSpace.vue";
import SecMagic from "../components/algo/SecMagic.vue";
import { useRoute } from "../lib/route";
import { MAX_DIGITS, MIN_DIGITS } from "../lib/scaling";
import { fmtInt, loadTraces, useTraces } from "../lib/trace";

const { doc, loading, error } = useTraces();
const { route, patch } = useRoute();

const p = route.value.params;
const traces = computed(() => doc.value?.traces ?? []);

// Two kinds of view: exact (a real recorded trace) and symbolic (a formula-only projection scaled by the slider).
const symbolic = ref(p.s === "1");
const traceId = ref<string | null>(p.t ?? null);
const selected = computed(() => traces.value.find((t) => t.id === traceId.value) ?? traces.value[0] ?? null);
// the final full-breakdown trace (largest exact N, 11 digits) — the reference the symbolic views scale from
const refTrace = computed(() => traces.value[traces.value.length - 1] ?? null);
const trace = computed(() => (symbolic.value ? refTrace.value : selected.value));

const clamp = (d: number) => Math.max(MIN_DIGITS, Math.min(MAX_DIGITS, d));
const digits = ref(
  Number(p.d) >= MIN_DIGITS && Number(p.d) <= MAX_DIGITS ? Number(p.d) : symbolic.value ? 30 : MIN_DIGITS,
);
const qr = ref(p.qr === "1");
const dep = ref(1);

function firstDep(): number {
  const t = trace.value;
  if (!t) return 1;
  return t.first_split_dep ?? t.elimination.null_space[0]?.dep_index ?? 1;
}
watch(trace, () => { dep.value = firstDep(); }, { immediate: true });
// when an exact trace first loads (and no explicit ?d), snap the scale slider to its digit count
watch(selected, (t) => { if (t && !symbolic.value && !p.d) digits.value = clamp(t.digits); }, { immediate: true });

function pickExact(id: string) {
  symbolic.value = false;
  traceId.value = id;
  const t = traces.value.find((x) => x.id === id);
  if (t) digits.value = clamp(t.digits);
}
function pickSym() {
  symbolic.value = true;
  // default the projection to 30 digits unless the slider is already in the symbolic range
  if (!(digits.value >= 20 && digits.value <= MAX_DIGITS)) digits.value = 30;
}

watch([digits, qr, trace, symbolic], () => {
  const q: Record<string, string> = { t: selected.value?.id ?? "", d: String(digits.value) };
  if (qr.value) q.qr = "1";
  if (symbolic.value) q.s = "1";
  patch(null, q);
});

onMounted(() => {
  if (!doc.value) loadTraces();
});
</script>

<template>
  <div class="explainer">
    <header class="hero">
      <div class="eyebrow">How factoring works · Quadratic Sieve</div>
      <h1>Factoring by finding two squares</h1>
      <p class="sub">
        Four real numbers traced end to end — then projected symbolically out to 50 digits. The exact traces are replayed from real runs of the repo's Python implementation; nothing is solved in your browser.
      </p>
      <div v-if="traces.length" class="picker" role="tablist" aria-label="Choose the traced N or a symbolic scale">
        <span class="label">Exact traces</span>
        <button v-for="t in traces" :key="t.id" role="tab" :class="{ active: !symbolic && t.id === selected?.id }" @click="pickExact(t.id)">{{ fmtInt(t.n) }}</button>
        <span class="divider" aria-hidden="true"></span>
        <button role="tab" class="sym" :class="{ active: symbolic }" @click="pickSym()" title="A formula-only projection — scale it with the slider in each section">Symbolic N</button>
        <span class="spacer"></span>
        <span class="chip" :title="doc?.generator">spec v{{ doc?.spec_version }}</span>
        <span v-if="doc?.git_commit" class="chip mono" title="commit the traces were generated at">{{ doc.git_commit }}</span>
      </div>
      <div v-if="symbolic" class="symnote">
        <b>Symbolic Scale Mode.</b> The diagrams below are a formula-derived projection to {{ digits }} digits (spec v1 cost models) — no number is factored here. The grids become far too small to draw, so each section keeps its shape and swaps in a symbolic view — drag the scale slider (20–50 digits) in any section to project further. Pick an exact trace above to return to a real run.
      </div>
    </header>

    <div v-if="loading && !doc" class="card empty">Loading traces…</div>
    <div v-else-if="error || !trace" class="card" style="border-color: var(--fail)">
      <div class="card-title" style="color: var(--fail)">Could not load metrics/traces.json</div>
      <div class="card-sub mono" style="margin: 6px 0 0">{{ error ?? "no traces in file" }}</div>
      <div class="card-sub" style="margin-top: 6px">Generate it from the real implementation: <code>python3 core/trace.py</code></div>
    </div>

    <template v-else>
      <SecIdea :trace="trace" />
      <SecFactorBase :trace="trace" :traces="traces" :symbolic="symbolic" v-model:digits="digits" v-model:qr="qr" />
      <SecSieve :trace="trace" :traces="traces" :symbolic="symbolic" v-model:digits="digits" v-model:qr="qr" />
      <SecNullSpace :trace="trace" :symbolic="symbolic" v-model:digits="digits" v-model:qr="qr" v-model:dep="dep" />
      <SecMagic :trace="trace" :symbolic="symbolic" v-model:dep="dep" v-model:digits="digits" v-model:qr="qr" />
      <footer class="end">
        That is the whole algorithm: <b>smooth squares → parity matrix → null space → difference of squares → gcd</b>.
        Source of truth: <code>core/spec/algorithm.md</code> · data: <code>metrics/traces.json</code> from <code>core/trace.py</code>.
      </footer>
    </template>
  </div>
</template>

<style scoped>
.explainer { max-width: 960px; margin: 0 auto; display: flex; flex-direction: column; gap: 28px; padding-bottom: 20px; }
.hero { padding: 8px 4px 0; }
.eyebrow { font-size: 11px; text-transform: uppercase; letter-spacing: .09em; color: var(--text-faint); font-weight: 700; }
h1 { font-size: 34px; letter-spacing: -.03em; margin: 4px 0 8px; line-height: 1.15; }
.sub { margin: 0 0 18px; color: var(--text-dim); font-size: 15.5px; line-height: 1.6; max-width: 720px; }
.picker { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.picker button { font-family: var(--font-mono); font-size: 12.5px; padding: 5px 13px; border-radius: 999px; }
.picker button.sym { font-size: 12px; }
.picker button.sym.active { border-color: var(--c3); background: var(--c3); color: #fff; }
.divider { width: 1px; align-self: stretch; min-height: 20px; background: var(--border); margin: 0 2px; }
.symnote { margin-top: 12px; border: 1px solid var(--c3); border-left: 3px solid var(--c3); border-radius: 12px; padding: 10px 14px; font-size: 12.5px; line-height: 1.6; color: var(--text-dim); background: var(--bg-elev); }
.symnote b { color: var(--text); }
.end { text-align: center; color: var(--text-dim); font-size: 13.5px; line-height: 1.7; padding: 6px 20px 0; }
.end b { color: var(--text); }
</style>
