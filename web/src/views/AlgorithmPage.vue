<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import AlgoIntro from "../components/algo/AlgoIntro.vue";
import ScalingExplorer from "../components/algo/ScalingExplorer.vue";
import StageSieve from "../components/algo/StageSieve.vue";
import StageNullspace from "../components/algo/StageNullspace.vue";
import StageSquares from "../components/algo/StageSquares.vue";
import { useRoute } from "../lib/route";
import { SPEC_ALPHA, SPEC_SCALE, type ScalingKnobs } from "../lib/scaling";
import { loadTraces, useTraces } from "../lib/trace";

const { doc, loading, error } = useTraces();
const { route, patch } = useRoute();

const p = route.value.params;
const digits = ref(Number(p.d) >= 3 && Number(p.d) <= 40 ? Number(p.d) : 11);
const knobs = ref<ScalingKnobs>({
  formula: p.f === "asym" ? "asymptotic" : "spec",
  alpha: Number(p.a) || SPEC_ALPHA,
  scale: Number(p.s) || SPEC_SCALE,
  margin: Number(p.k) || 1,
  qr: p.qr === "1",
});
const traceId = ref<string | null>(p.t ?? null);
const chosen = ref<number[]>([]);

const traces = computed(() => doc.value?.traces ?? []);
const trace = computed(() => traces.value.find((t) => t.id === traceId.value) ?? traces.value[0] ?? null);

function firstSplit(): number[] {
  const t = trace.value;
  if (!t) return [];
  const idx = t.first_split_dep ?? 1;
  return t.elimination.null_space.map((_, j) => j).filter((j) => (idx >> j) & 1);
}
watch(trace, () => (chosen.value = firstSplit()), { immediate: true });

// keep the URL hash in sync (replaceState) so a refresh stays on this view
watch(
  [digits, knobs, trace],
  () => {
    const k = knobs.value;
    const q: Record<string, string> = { d: String(digits.value), t: trace.value?.id ?? "" };
    if (k.formula === "asymptotic") {
      q.f = "asym";
      q.a = k.alpha.toFixed(3);
      q.s = k.scale.toFixed(2);
      q.k = k.margin.toFixed(2);
    }
    if (k.qr) q.qr = "1";
    patch(null, q);
  },
  { deep: true },
);

onMounted(() => {
  if (!doc.value) loadTraces();
});
</script>

<template>
  <div class="stack">
    <AlgoIntro :spec-version="doc?.spec_version ?? null" />

    <div v-if="loading && !doc" class="card empty">Loading traces…</div>
    <div v-else-if="error || !trace" class="card" style="border-color: var(--fail)">
      <div class="card-title" style="color: var(--fail)">Could not load metrics/traces.json</div>
      <div class="card-sub mono" style="margin: 6px 0 0">{{ error ?? "no traces in file" }}</div>
      <div class="card-sub" style="margin-top: 6px">Generate it from the real implementation: <code>python3 core/trace.py</code></div>
    </div>

    <template v-else>
      <ScalingExplorer v-model:digits="digits" v-model:knobs="knobs" :traces="traces" />

      <section class="card">
        <div class="row">
          <div>
            <div class="eyebrow">Walkthrough of real runs</div>
            <h2 style="font-size: 18px; margin-top: 2px">Pick a recorded trace</h2>
          </div>
          <div class="spacer"></div>
          <span class="chip">generated {{ doc?.generated_at?.slice(0, 16).replace("T", " ") }} UTC</span>
          <span v-if="doc?.git_commit" class="chip mono">{{ doc.git_commit }}</span>
          <span class="chip">{{ doc?.generator }}</span>
        </div>
        <div class="picker">
          <button v-for="t in traces" :key="t.id" :class="{ active: t.id === trace.id }" @click="traceId = t.id">
            <b class="mono">{{ t.n }}</b>
            <span>{{ t.digits }} digits · {{ t.M }} × {{ t.B }}</span>
            <span class="dim">{{ t.p }} × {{ t.q }}</span>
          </button>
        </div>
        <div class="facts">
          <span class="chip">⌈√N⌉ = {{ trace.sqrt_n_ceil }}</span>
          <span class="chip">B = {{ trace.B }}</span>
          <span class="chip">|FB| = {{ trace.factor_base.length }}</span>
          <span class="chip">M = {{ trace.M }}</span>
          <span class="chip">scanned {{ trace.sieve.scanned.toLocaleString() }}</span>
          <span class="chip">relations {{ trace.sieve.relations_found }}</span>
          <span class="chip">rank {{ trace.elimination.rank }}</span>
          <span class="chip warn">nullity {{ trace.elimination.nullity }}</span>
          <span class="chip pass">N = {{ trace.p }} × {{ trace.q }}</span>
        </div>
      </section>

      <StageSieve :trace="trace" />
      <StageNullspace :trace="trace" v-model:chosen="chosen" />
      <StageSquares :trace="trace" v-model:chosen="chosen" />
    </template>
  </div>
</template>

<style scoped>
.picker { display: flex; gap: 10px; flex-wrap: wrap; margin: 14px 0 12px; }
.picker button { display: flex; flex-direction: column; align-items: flex-start; gap: 1px; padding: 8px 14px; text-align: left; min-width: 170px; }
.picker button span { font-size: 11.5px; color: var(--text-dim); }
.picker button.active span { color: var(--accent); }
.dim { color: var(--text-faint) !important; }
.facts { display: flex; gap: 6px; flex-wrap: wrap; }
</style>
