<script setup lang="ts">
import { computed, onMounted, ref, watchEffect } from "vue";
import RunSelector from "./components/RunSelector.vue";
import KpiCards from "./components/KpiCards.vue";
import ConformanceMatrix from "./components/ConformanceMatrix.vue";
import VectorTable from "./components/VectorTable.vue";
import PipelineHeatmap from "./components/PipelineHeatmap.vue";
import ScalingChart from "./components/charts/ScalingChart.vue";
import SpeedupRatioChart from "./components/charts/SpeedupRatioChart.vue";
import StageShareChart from "./components/charts/StageShareChart.vue";
import HistoryChart from "./components/charts/HistoryChart.vue";
import AlgorithmPage from "./views/AlgorithmPage.vue";
import LogPage from "./views/LogPage.vue";
import { PAGES, useRoute } from "./lib/route";
import type { Metric, Source } from "./sweepData";
import { describeTiers } from "./sweepData";
import { fmtDate, langNames, shortCommit } from "./metrics";
import { useMetrics } from "./useData";
import { useTheme } from "./useTheme";
import type { RuntimeView } from "./runtimes";
import { familyLabel, multiRuntimeFamilies, registerMeta, runtimeView, setRuntimeView, visibleLangs } from "./runtimes";
import { setTimeUnit, timeUnit } from "./units";

const { runs, loading, error, loadMetrics, sweep, sweepError, loadSweep } = useMetrics();
const { theme, toggle } = useTheme();
const { route, go } = useRoute();

// Shared by the three sweep charts: warm batch sweep vs cold conformance run, in-process vs wall time.
const source = ref<Source>("warm");
const metric = ref<Metric>("inner");

const selectedId = ref<string | null>(null);

const current = computed(() => runs.value.find((r) => r.id === selectedId.value) ?? null);
// Every runtime target: registration order in the run, extended by sweep-only targets.
const allLangs = computed(() => {
  const names = langNames(current.value);
  for (const n of Object.keys(sweep.value?.languages ?? {})) if (!names.includes(n)) names.push(n);
  return names;
});
// family / label / runtime / headline from the recorded data (inferred for legacy "python" / "csharp" runs).
watchEffect(() => registerMeta(runs.value, sweep.value));

// Runtime view switch: Latest per language (headline target per family) / All runtimes / one family's runtimes.
const families = computed(() => [...multiRuntimeFamilies(allLangs.value)].sort((a, b) => familyLabel(a).localeCompare(familyLabel(b))));
const view = computed<RuntimeView>(() => {
  const v = runtimeView.value;
  return v.startsWith("family:") && !families.value.includes(v.slice(7)) ? "latest" : v;
});
const langs = computed(() => visibleLangs(allLangs.value, view.value));
const viewTitle = computed(() => {
  if (view.value === "all") return "Every registered runtime target";
  if (view.value === "latest") return "One headline runtime per language family";
  return familyLabel(view.value.slice(7)) + " runtimes side by side";
});

function pickLatest() {
  selectedId.value = runs.value.length ? runs.value[runs.value.length - 1].id : null;
}

async function refresh() {
  await Promise.all([loadMetrics(), loadSweep()]);
  if (!current.value) pickLatest();
}

onMounted(async () => {
  await Promise.all([loadMetrics(), loadSweep()]);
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
      <button v-if="route.page === 'metrics'" @click="refresh" title="Reload metrics/runs.json and metrics/sweep.json">↻ Refresh</button>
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

        <div v-if="current" class="stack" style="margin-top: 16px">
          <div class="view-bar">
            <div class="controls">
              <span class="label">View</span>
              <div class="control-group" :title="viewTitle">
                <button :class="{ active: view === 'latest' }" title="One headline runtime per language (core/langs.json headline: true)" @click="setRuntimeView('latest')">Latest</button>
                <button :class="{ active: view === 'all' }" title="Every registered runtime target" @click="setRuntimeView('all')">All</button>
                <button v-for="f in families" :key="f" :class="{ active: view === 'family:' + f }" :title="familyLabel(f) + ' runtimes only; speed-up baseline = oldest runtime'" @click="setRuntimeView(('family:' + f) as RuntimeView)">{{ familyLabel(f) }}</button>
              </div>
              <div class="control-group" title="Warm: one batch process per language (no start-up / JIT in the timings). Cold: conformance run, a fresh process per vector.">
                <button :class="{ active: source === 'warm' }" :disabled="!sweep" @click="source = 'warm'">Warm sweep</button>
                <button :class="{ active: source === 'cold' }" @click="source = 'cold'">Cold conformance</button>
              </div>
              <div class="control-group" title="Inner: timed inside the process around parse + factor. Wall: seen by the caller (batch round trip / whole process).">
                <button :class="{ active: metric === 'inner' }" @click="metric = 'inner'">Inner</button>
                <button :class="{ active: metric === 'wall' }" @click="metric = 'wall'">Wall</button>
              </div>
              <div class="control-group" title="Time unit for every chart, heat-map cell, table column and tooltip">
                <button :class="{ active: timeUnit === 'ms' }" @click="setTimeUnit('ms')">ms</button>
                <button :class="{ active: timeUnit === 's' }" @click="setTimeUnit('s')">s</button>
              </div>
            </div>
          </div>
          <KpiCards :run="current" :sweep="sweep" :langs="langs" />
          <PipelineHeatmap :run="current" :sweep="sweep" :langs="langs" />

          <div class="section-head">
            <h2>N-digit sweep</h2>
            <span v-if="sweep" class="mono sweep-meta">
              <span v-if="sweep.seeds?.length" :title="'seeds: ' + sweep.seeds.join(', ')" style="cursor: help">{{ sweep.seeds.length }} {{ sweep.seed_mode === "multi-rotated" || sweep.seed_mode === "random" ? "rotated " : "" }}seeds</span>
              <template v-else>seed {{ sweep.seed }}{{ sweep.seed_mode === "random" ? " (random)" : "" }}</template> · balanced semiprimes {{ describeTiers(sweep.tiers) || sweep.min_digits + "–" + sweep.max_digits + " digits" }} ·
              {{ sweep.timeout_s }} s cutoff · {{ sweep.recorded_at ? fmtDate(sweep.recorded_at) : "" }} · {{ shortCommit(sweep.git_commit ?? null) }}
            </span>
            <span v-else class="mono sweep-meta">no sweep recorded: <code>python3 core/sweep.py --record</code> <template v-if="sweepError">({{ sweepError }})</template></span>
          </div>
          <ScalingChart :run="current" :sweep="sweep" :langs="langs" :source="source" :metric="metric" />
          <SpeedupRatioChart :run="current" :sweep="sweep" :langs="langs" :source="source" :metric="metric" />
          <StageShareChart :run="current" :sweep="sweep" :langs="langs" :source="source" />

          <div class="section-head"><h2>History &amp; conformance</h2></div>
          <HistoryChart :runs="runs" />
          <ConformanceMatrix :run="current" :langs="langs" />
          <VectorTable :run="current" :sweep="sweep" :langs="langs" />
        </div>
      </template>
    </template>

    <footer class="foot" v-if="route.page === 'metrics'">
      Data: <code>metrics/runs.json</code> (<code>core/verify.py --record</code>) · <code>metrics/sweep.json</code> (<code>core/sweep.py --record</code>) · built with Vite+ &amp; Vue 3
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
.section-head { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; margin-top: 14px; padding-bottom: 4px; border-bottom: 1px solid var(--border-soft); }
.section-head h2 { font-size: 17px; }
.sweep-meta { font-size: 11.5px; color: var(--text-faint); }
.view-bar { position: sticky; top: var(--nav-h, 0px); z-index: 30; padding: 8px 0; margin: -8px 0 -4px; background: color-mix(in srgb, var(--bg) 88%, transparent); backdrop-filter: blur(8px); border-bottom: 1px solid var(--border-soft); }
.view-bar .controls { justify-content: flex-end; }
.view-bar .label { margin-right: 2px; }
.foot { color: var(--text-faint); font-size: 12px; text-align: center; margin-top: 40px; }
.foot code { color: var(--text-dim); }
</style>
