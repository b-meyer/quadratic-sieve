<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import RunSelector from "./components/RunSelector.vue";
import KpiCards from "./components/KpiCards.vue";
import ConformanceMatrix from "./components/ConformanceMatrix.vue";
import VectorTable from "./components/VectorTable.vue";
import PipelineDiagram from "./components/PipelineDiagram.vue";
import TimingBarChart from "./components/charts/TimingBarChart.vue";
import ScalingChart from "./components/charts/ScalingChart.vue";
import HistoryChart from "./components/charts/HistoryChart.vue";
import AlgorithmPage from "./views/AlgorithmPage.vue";
import LogPage from "./views/LogPage.vue";
import { PAGES, useRoute } from "./lib/route";
import { langNames } from "./metrics";
import { useMetrics } from "./useData";
import { useTheme } from "./useTheme";

const { runs, loading, error, loadMetrics } = useMetrics();
const { theme, toggle } = useTheme();
const { route, go, patch } = useRoute();

const selectedId = ref<string | null>(null);

const current = computed(() => runs.value.find((r) => r.id === selectedId.value) ?? null);
const langs = computed(() => langNames(current.value));

type Tab = "overview" | "timings" | "conformance" | "pipeline";
const TAB_IDS: Tab[] = ["overview", "timings", "conformance", "pipeline"];
const tab = computed<Tab>({
  get: () => (TAB_IDS.includes(route.value.sub as Tab) ? (route.value.sub as Tab) : "overview"),
  set: (v) => patch(v, {}),
});
const tabs: { id: Tab; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "timings", label: "Timings" },
  { id: "conformance", label: "Conformance" },
  { id: "pipeline", label: "Pipeline" },
];

function pickLatest() {
  selectedId.value = runs.value.length ? runs.value[runs.value.length - 1].id : null;
}

async function refresh() {
  await loadMetrics();
  if (!current.value) pickLatest();
}

onMounted(async () => {
  await loadMetrics();
  pickLatest();
});
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <div class="brand">
        <span class="brand-mark"></span>
        <span class="brand-name">QSP</span>
      </div>
      <nav class="pages" aria-label="Top-level pages">
        <button v-for="p in PAGES" :key="p.id" :class="{ active: route.page === p.id }" @click="go(p.id)">{{ p.label }}</button>
      </nav>
      <div class="spacer"></div>
      <button v-if="route.page === 'metrics'" @click="refresh" title="Reload metrics/runs.json">↻ Refresh</button>
      <button @click="toggle" :title="'Switch to ' + (theme === 'dark' ? 'light' : 'dark') + ' theme'">
        {{ theme === "dark" ? "☀" : "☾" }} {{ theme === "dark" ? "Light" : "Dark" }}
      </button>
    </header>

    <AlgorithmPage v-if="route.page === 'algorithm'" />
    <LogPage v-else-if="route.page === 'log'" />

    <div v-else-if="loading" class="card empty">Loading metrics…</div>

    <template v-else>
      <div v-if="error" class="card" style="border-color: var(--fail); margin-bottom: 16px">
        <div class="card-title" style="color: var(--fail)">Could not load metrics/runs.json</div>
        <div class="card-sub mono" style="margin: 6px 0 0">{{ error }}</div>
        <div class="card-sub" style="margin-top: 6px">
          Record a run first: <code>python3 core/verify.py --tier all --record</code>
        </div>
      </div>

      <div v-if="!runs.length" class="card empty">
        No runs recorded yet. Run <code>python3 core/verify.py --tier all --record --note "…"</code> to populate the dashboard.
      </div>

      <template v-else>
        <RunSelector :runs="runs" :selected-id="selectedId" @select="selectedId = $event" />

        <nav class="tabs">
          <button v-for="t in tabs" :key="t.id" :class="{ active: tab === t.id }" @click="tab = t.id">{{ t.label }}</button>
        </nav>

        <div v-if="current" class="stack">
          <template v-if="tab === 'overview'">
            <KpiCards :run="current" />
            <HistoryChart :runs="runs" />
            <ScalingChart :run="current" :langs="langs" />
          </template>

          <template v-else-if="tab === 'timings'">
            <TimingBarChart :run="current" :langs="langs" />
            <ScalingChart :run="current" :langs="langs" />
          </template>

          <template v-else-if="tab === 'conformance'">
            <ConformanceMatrix :run="current" :langs="langs" />
            <VectorTable :run="current" :langs="langs" />
          </template>

          <template v-else>
            <PipelineDiagram />
          </template>
        </div>
      </template>
    </template>

    <footer class="foot" v-if="route.page === 'metrics'">
      Data: <code>metrics/runs.json</code> · record with <code>core/verify.py --record</code> · built with Vite+ &amp; Vue 3
    </footer>
    <footer class="foot" v-else-if="route.page === 'algorithm'">
      Data: <code>metrics/traces.json</code> · regenerate with <code>core/trace.py</code> (real <code>langs/python</code> runs) · built with Vite+ &amp; Vue 3
    </footer>
    <footer class="foot" v-else>
      Data: <code>metrics/changelog.json</code> · append with <code>core/log_entry.py</code> · built with Vite+ &amp; Vue 3
    </footer>
  </div>
</template>

<style scoped>
.topbar { display: flex; align-items: center; gap: 10px; padding: 20px 0 18px; }
.brand { display: flex; align-items: baseline; gap: 8px; }
.brand-mark { width: 14px; height: 14px; border-radius: 4px; background: var(--accent); align-self: center; }
.brand-name { font-size: 18px; font-weight: 750; letter-spacing: -0.02em; }
.pages { display: inline-flex; gap: 4px; margin-left: 18px; padding: 3px; border: 1px solid var(--border); border-radius: 10px; background: var(--bg-elev); }
.pages button { border: none; background: transparent; padding: 5px 16px; font-weight: 600; }
.pages button.active { background: var(--accent-soft); color: var(--accent); }
.tabs { display: flex; gap: 8px; margin: 16px 0; flex-wrap: wrap; }
.tabs button { padding: 8px 16px; }
.foot { color: var(--text-faint); font-size: 12px; text-align: center; margin-top: 40px; }
.foot code { color: var(--text-dim); }
</style>
