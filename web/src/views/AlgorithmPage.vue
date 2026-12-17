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
const traceId = ref<string | null>(p.t ?? null);
// default to the smallest recorded N: every prime, row and bit stays legible
const trace = computed(() => traces.value.find((t) => t.id === traceId.value) ?? traces.value[0] ?? null);

const clamp = (d: number) => Math.max(MIN_DIGITS, Math.min(MAX_DIGITS, d));
const digits = ref(Number(p.d) >= MIN_DIGITS && Number(p.d) <= MAX_DIGITS ? Number(p.d) : MIN_DIGITS);
const qr = ref(p.qr === "1");
const dep = ref(1);

function firstDep(): number {
  const t = trace.value;
  if (!t) return 1;
  return t.first_split_dep ?? t.elimination.null_space[0]?.dep_index ?? 1;
}
watch(
  trace,
  (t) => {
    dep.value = firstDep();
    if (t && !p.d) digits.value = clamp(t.digits);
  },
  { immediate: true },
);
function pick(id: string) {
  traceId.value = id;
  const t = traces.value.find((x) => x.id === id);
  if (t) digits.value = clamp(t.digits);
}

watch([digits, qr, trace], () => {
  const q: Record<string, string> = { t: trace.value?.id ?? "", d: String(digits.value) };
  if (qr.value) q.qr = "1";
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
        One number traced end to end — then scaled from 5 to 50 digits. Everything shown is replayed from real runs of the repo's Python implementation; nothing is solved in your browser.
      </p>
      <div v-if="trace" class="picker" role="tablist" aria-label="Choose the traced N">
        <span class="label">Trace</span>
        <button v-for="t in traces" :key="t.id" role="tab" :class="{ active: t.id === trace.id }" @click="pick(t.id)">{{ fmtInt(t.n) }}</button>
        <span class="spacer"></span>
        <span class="chip" :title="doc?.generator">spec v{{ doc?.spec_version }}</span>
        <span v-if="doc?.git_commit" class="chip mono" title="commit the traces were generated at">{{ doc.git_commit }}</span>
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
      <SecFactorBase :trace="trace" :traces="traces" v-model:digits="digits" v-model:qr="qr" />
      <SecSieve :trace="trace" :traces="traces" v-model:digits="digits" v-model:qr="qr" />
      <SecNullSpace :trace="trace" v-model:digits="digits" v-model:qr="qr" v-model:dep="dep" />
      <SecMagic :trace="trace" v-model:dep="dep" />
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
.end { text-align: center; color: var(--text-dim); font-size: 13.5px; line-height: 1.7; padding: 6px 20px 0; }
.end b { color: var(--text); }
</style>
