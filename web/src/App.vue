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

const { runs, loading, error, loadMetrics, sweep, sweepError, loadSweep, quickSweep, loadQuickSweep } = useMetrics();
const { theme, toggle } = useTheme();
const { route, go } = useRoute();

// Shared by the three sweep charts: Full sweep / Quick bench (both warm batch sweeps) vs cold Conformance run,
// in-process vs wall time. Defaults to Full sweep, falling back to Quick bench, then Conformance, when missing.
type SourcePick = "full" | "quick" | "cold";
const picked = ref<SourcePick | null>(null);
const source = computed<SourcePick>(() => {
  const p = picked.value;
  if ((p === "full" && sweep.value) || (p === "quick" && quickSweep.value) || p === "cold") return p;
  return sweep.value ? "full" : quickSweep.value ? "quick" : "cold";
});
/** The warm sweep behind every sweep widget: Quick bench file for "quick", metrics/sweep.json otherwise. */
const activeSweep = computed(() => (source.value === "quick" ? quickSweep.value : sweep.value));
/** Charts only distinguish warm sweep vs cold conformance. */
const chartSource = computed<Source>(() => (source.value === "cold" ? "cold" : "warm"));
const quickAnchors = computed(() => activeSweep.value?.anchor_digits ?? []);
const metric = ref<Metric>("inner");

const selectedId = ref<string | null>(null);

const current = computed(() => runs.value.find((r) => r.id === selectedId.value) ?? null);
// Every runtime target: registration order in the run, extended by sweep-only targets.
const allLangs = computed(() => {
  const names = langNames(current.value);
  for (const sw of [sweep.value, quickSweep.value]) for (const n of Object.keys(sw?.languages ?? {})) if (!names.includes(n)) names.push(n);
  return names;
});
// family / label / runtime / headline from the recorded data (inferred for legacy "python" / "csharp" runs).
watchEffect(() => registerMeta(runs.value, sweep.value ?? quickSweep.value));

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
  await Promise.all([loadMetrics(), loadSweep(), loadQuickSweep()]);
  if (!current.value) pickLatest();
}

onMounted(async () => {
  await Promise.all([loadMetrics(), loadSweep(), loadQuickSweep()]);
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
      <button v-if="route.page === 'metrics'" @click="refresh" title="Reload metrics/runs.json, metrics/sweep.json and metrics/sweep-quick.json">↻ Refresh</button>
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
              <div class="control-group" title="Full sweep: warm 3-48d ladder (ceilings). Quick bench: 7 anchor digits x 3 seeds, ~1 minute (day-to-day performance checks). Conformance: cold run, a fresh process per vector. Both sweeps keep one warm batch process per language (no start-up / JIT in the timings).">
                <button :class="{ active: source === 'full' }" :disabled="!sweep" title="Warm 3-48d ladder with rotated seeds (metrics/sweep.json)" @click="picked = 'full'">Full sweep</button>
                <button :class="{ active: source === 'quick' }" :disabled="!quickSweep" title="Fast analog: sparse anchor digits x 3 rotated seeds, short cutoff (metrics/sweep-quick.json)" @click="picked = 'quick'">Quick bench</button>
                <button :class="{ active: source === 'cold' }" title="Conformance run: a fresh process per vector (metrics/runs.json)" @click="picked = 'cold'">Conformance</button>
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
          <KpiCards :run="current" :sweep="activeSweep" :langs="langs" />
          <PipelineHeatmap :key="source === 'quick' ? 'quick' : 'full'" :run="current" :sweep="activeSweep" :langs="langs" />

          <div class="section-head">
            <h2>N-digit sweep</h2>
            <span v-if="activeSweep" class="mono sweep-meta">
              <template v-if="quickAnchors.length"><b>Quick bench</b> · </template>
              <span v-if="activeSweep.seeds?.length" :title="'seeds: ' + activeSweep.seeds.join(', ')" style="cursor: help">{{ activeSweep.seeds.length }} {{ activeSweep.seed_mode === "multi-rotated" || activeSweep.seed_mode === "random" ? "rotated " : "" }}seeds</span>
              <template v-else>seed {{ activeSweep.seed }}{{ activeSweep.seed_mode === "random" ? " (random)" : "" }}</template> ·
              <template v-if="quickAnchors.length">anchors {{ quickAnchors.join(", ") }}d ×{{ activeSweep.tiers?.[0]?.per_digit ?? activeSweep.seeds?.length ?? 3 }}</template>
              <template v-else>balanced semiprimes {{ describeTiers(activeSweep.tiers) || activeSweep.min_digits + "–" + activeSweep.max_digits + " digits" }}</template> ·
              {{ activeSweep.timeout_s }} s cutoff · {{ activeSweep.recorded_at ? fmtDate(activeSweep.recorded_at) : "" }} · {{ shortCommit(activeSweep.git_commit ?? null) }}
            </span>
            <span v-else-if="source === 'quick'" class="mono sweep-meta">no quick bench recorded: <code>python3 core/sweep.py --quick --record</code></span>
            <span v-else class="mono sweep-meta">no sweep recorded: <code>python3 core/sweep.py --record</code> <template v-if="sweepError">({{ sweepError }})</template></span>
          </div>
          <ScalingChart :run="current" :sweep="activeSweep" :langs="langs" :source="chartSource" :metric="metric" />
          <SpeedupRatioChart :run="current" :sweep="activeSweep" :langs="langs" :source="chartSource" :metric="metric" />
          <StageShareChart :run="current" :sweep="activeSweep" :langs="langs" :source="chartSource" />

          <div class="section-head"><h2>History &amp; conformance</h2></div>
          <HistoryChart :runs="runs" />
          <ConformanceMatrix :run="current" :langs="langs" />
          <VectorTable :run="current" :sweep="activeSweep" :langs="langs" />
        </div>
      </template>
    </template>

    <footer class="foot" v-if="route.page === 'metrics'">
      Data: <code>metrics/runs.json</code> (<code>core/verify.py --record</code>) · <code>metrics/sweep.json</code> (<code>core/sweep.py --record</code>) · <code>metrics/sweep-quick.json</code> (<code>core/sweep.py --quick --record</code>) · built with Vite+ &amp; Vue 3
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
